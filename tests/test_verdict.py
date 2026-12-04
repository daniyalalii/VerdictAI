import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from services.contracts import Change, Dimension, Objection, Verdict, VerdictInput
from services.verdict.engine import apply_objections, decide, load_rules, with_what_if
from services.verdict.main import app

RULES = load_rules()


@pytest.fixture
def case():
    return VerdictInput.model_validate({
        "idea_id": "worked-example", "version": 1, "run_id": "run-1",
        "profile": {
            "user_id": "student", "skills": ["python"], "hours_per_week": 10,
            "weeks_available": 10, "team_size": 2, "compute": "laptop",
            "goal": "portfolio", "interests": [],
        },
        "evidence": [
            {"evidence_id": f"card-{i}#c0", "card_id": f"card-{i}", "quote": "Example observation",
             "source": "hn" if i < 2 else "github", "url": f"https://example.com/{i}"}
            for i in range(5)
        ],
        "scores": [
            {"dimension": name, "score": score,
             "confidence": 0.7 if name == Dimension.DEMAND else 0.85,
             "evidence_ids": ["card-0#c0"], "features": {"n_sources": 5},
             "reason": "Fixture score", "rubric_version": f"{name}@v1", "model": "fixture@v1"}
            for name, score in zip(Dimension, (3.5, 2, 3, 4, 3.5, 4.5), strict=True)
        ],
        "estimated_hours": 160,
    })


def change_scores(case, overrides, **fields):
    return case.model_copy(update={"scores": [
        entry.model_copy(update={"score": overrides.get(entry.dimension, entry.score), **fields})
        for entry in case.scores
    ]})


def test_worked_example(case):
    verdict = decide(case, RULES)
    assert verdict.verdict == Verdict.GO
    assert verdict.score == 70.5
    assert verdict.stability == "BORDERLINE"
    assert verdict.sensitivity.runs == 14
    scenario = next(s for s in verdict.sensitivity.scenarios
                    if s.dimension == Dimension.FEASIBILITY and s.adjustment == "weight")
    assert scenario.direction == "down"
    assert scenario.score == pytest.approx(69.8666666667)
    proposal = with_what_if(case, RULES, [
        Change(change="Larger effort", dimension=Dimension.COMPETITION, proposed_score=3,
               estimated_change_hours=25),
        Change(change="Narrow the user segment", dimension=Dimension.COMPETITION, proposed_score=3,
               estimated_change_hours=4),
    ]).what_would_make_go[0]
    assert proposal.change == "Narrow the user segment"
    assert proposal.new_score == 73.5
    assert proposal.stability == "STABLE"
    assert case.version == 1 and case.scores[1].score == 2


def test_improved_example_can_still_flip_with_learning_uncertainty(case):
    improved = change_scores(case, {Dimension.COMPETITION: 3})
    scores = [
        entry.model_copy(update={"confidence": 0.6}) if entry.dimension == Dimension.LEARNING else entry
        for entry in improved.scores
    ]
    result = decide(improved.model_copy(update={"scores": scores}), RULES)
    assert result.score == 73.5
    assert result.stability == "BORDERLINE"
    assert result.sensitivity.scenarios[0].dimension == Dimension.LEARNING


def test_gates_in_order_and_profile_fit(case):
    changed = case.model_dump(mode="json")
    changed["profile"]["team_size"] = 1
    changed["legal_or_safety_blocker"] = "Prohibited data collection"
    changed["duplicate"] = {"name": "Existing app", "evidence_id": "card-0#c0"}
    changed["scores"][2]["score"] = 2.9
    changed["evidence"] = changed["evidence"][:2]
    result = decide(VerdictInput.model_validate(changed), RULES)
    assert result.verdict == Verdict.INSUFFICIENT
    assert result.gates["feasibility"] == "not_checked"
    changed["evidence"] = case.model_dump(mode="json")["evidence"]
    result = decide(VerdictInput.model_validate(changed), RULES)
    assert result.verdict == Verdict.NO_GO and "60 more person-hours" in result.reason
    changed["profile"]["team_size"] = 2
    result = decide(VerdictInput.model_validate(changed), RULES)
    assert result.verdict == Verdict.NO_GO and "Prohibited data collection" in result.reason
    changed["legal_or_safety_blocker"] = None
    result = decide(VerdictInput.model_validate(changed), RULES)
    assert result.verdict == Verdict.NO_GO and "Existing app" in result.reason
    changed["scores"][2]["score"] = 3
    result = decide(VerdictInput.model_validate(changed), RULES)
    assert result.verdict == Verdict.GO
    assert result.gates["duplicate"] == "pass"


@pytest.mark.parametrize(("score", "expected"), [
    (2.49, Verdict.NO_GO), (2.5, Verdict.PIVOT), (3.49, Verdict.PIVOT), (3.5, Verdict.GO),
])
def test_threshold_edges(case, score, expected):
    changed = change_scores(case, dict.fromkeys(Dimension, score))
    assert decide(changed, RULES).verdict == expected


def test_floor_scope_and_precedence(case):
    base = change_scores(case, dict.fromkeys(Dimension, 5))
    assert decide(change_scores(base, {Dimension.LEARNING: 0}), RULES).verdict == Verdict.GO
    assert decide(change_scores(base, {Dimension.RISK: 1.5}), RULES).verdict == Verdict.GO
    assert decide(change_scores(base, {Dimension.RISK: 1.49}), RULES).verdict == Verdict.PIVOT
    assert decide(change_scores(base, dict.fromkeys(Dimension, 1)), RULES).verdict == Verdict.NO_GO


def test_confidence_and_abstention(case):
    changed = change_scores(case, {}, confidence=0.28)
    assert decide(changed, RULES).verdict == Verdict.INSUFFICIENT
    changed = change_scores(case, {}, confidence=2 / 7)
    assert decide(changed, RULES).confidence == pytest.approx(0.5)
    assert decide(changed, RULES).verdict == Verdict.GO
    data = case.model_dump(mode="json")
    data["scores"][0].update(score=None, confidence=0, evidence_ids=[])
    verdict = decide(VerdictInput.model_validate(data), RULES)
    assert verdict.verdict == Verdict.INSUFFICIENT and "demand_pain" in verdict.reason
    assert decide(case.model_copy(update={"estimated_hours": None}), RULES).gates["feasibility"] == "unknown"


def test_independence_and_references(case):
    data = case.model_dump(mode="json")
    for record in data["evidence"]:
        record["origin_id"] = "syndicated"
    assert decide(VerdictInput.model_validate(data), RULES).verdict == Verdict.INSUFFICIENT
    data["scores"][0]["evidence_ids"] = ["invented"]
    with pytest.raises(ValidationError, match="must have been retrieved"):
        VerdictInput.model_validate(data)


def test_objections_bound_scores_and_deduplicate(case):
    objections = [
        Objection(dimension=Dimension.COMPETITION, claim=claim, evidence_ids=[ref], supported=supported)
        for claim, ref, supported in [
            ("One", "card-1#c0", True), (" ONE ", "card-1#c0", True),
            ("Two", "card-2#c0", True), ("Three", "card-3#c0", True),
            ("Ignore", "card-4#c0", False), ("Invented", "unknown", True),
        ]
    ]
    revised = apply_objections(case, objections)
    assert revised.scores[1].score == 1
    assert revised.scores[1].confidence == pytest.approx(0.55)
    assert case.scores[1].score == 2


def test_api(case):
    client = TestClient(app)
    response = client.post("/verdict", json={"case": case.model_dump(mode="json")})
    assert response.status_code == 200
    assert response.json()["verdict"] == "GO"
    assert client.get("/health").status_code == client.get("/ready").status_code == 200
    assert client.post("/verdict", json={"case": {}}).status_code == 422
