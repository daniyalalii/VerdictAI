import pytest

from services.contracts import Evidence, ProfileFields
from services.discovery_contracts import Analysis, Gap, IdeationRequest
from services.ideation.debate import debate

NEED = "Teachers need offline attendance and timestamp exports."
AFFIRMATIVE = "Classroom Scheduler already supports offline attendance and timestamp exports."


def record(identifier, quote, niche="education", origin=None):
    return Evidence.model_validate({
        "evidence_id": identifier, "card_id": identifier, "quote": quote, "source": "github",
        "url": f"https://example.test/{identifier}", "niche_tags": [niche], "origin_id": origin,
    })


@pytest.mark.parametrize(("quote", "niche", "origin", "disposition"), [
    (AFFIRMATIVE, "education", "independent", "defeated"),
    (AFFIRMATIVE, "education", "original", "advances"),
    (AFFIRMATIVE, "logistics", "independent", "advances"),
    ("Classroom Scheduler does not already support offline attendance and timestamp exports.",
     "education", "independent", "advances"),
    ("Offline attendance and timestamp exports are pending. Classroom Scheduler already supports cloud photos.",
     "education", "independent", "advances"),
    ("Does Classroom Scheduler already support offline attendance and timestamp exports?",
     "education", "independent", "advances"),
])
def test_only_independent_affirmative_feature_evidence_defeats_a_gap(quote, niche, origin, disposition):
    profile = ProfileFields.model_validate({
        "skills": ["python"], "hours_per_week": 10, "weeks_available": 8, "team_size": 1,
        "compute": "laptop", "goal": "course_project", "interests": ["education"],
    })
    result = debate(IdeationRequest(
        profile=profile, analysis=Analysis(niches=[], gaps=[Gap(claim=NEED, niche="education", evidence_id="gap")]),
        evidence=[record("gap", NEED, origin="original"), record("objection", quote, niche, origin)],
    ))
    assert result.decisions[0].disposition == disposition
    if disposition == "defeated":
        assert result.decisions[0].gap_evidence_id == "gap"
        assert result.decisions[0].evidence_id == "objection"
        assert not result.proposals
    else:
        assert result.proposals[0].gap.evidence_id == "gap"
