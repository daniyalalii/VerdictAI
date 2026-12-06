import json
from pathlib import Path

from services.contracts import Dimension


def test_each_dimension_has_versioned_anchors_and_worked_examples():
    root = Path(__file__).resolve().parents[1] / "rubrics"
    for dimension in Dimension:
        rubric = json.loads((root / f"{dimension}-v1.json").read_text(encoding="utf-8"))
        assert rubric["dimension"] == dimension
        assert rubric["version"] == f"{dimension}@v1"
        assert set(rubric["anchors"]) == {str(score) for score in range(6)}
        assert {case["expected"]["score"] for case in rubric["examples"]} == set(range(6))
        assert all(case["input"] and case["expected"]["evidence_ids"] for case in rubric["examples"])
