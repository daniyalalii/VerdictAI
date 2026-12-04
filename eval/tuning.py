"""Compare baseline and tuned verdict policies using disjoint human-labelled ideas."""

import argparse
import json
from itertools import product
from pathlib import Path
from typing import Literal

from pydantic import Field

from services.contracts import Contract, Dimension, Thresholds, Verdict, VerdictInput
from services.verdict.engine import Rules, decide, load_rules


class Label(Contract):
    idea_id: str
    labelled_by: list[str] = Field(min_length=1)
    partition: Literal["calibration", "holdout"]
    expected: Verdict
    case: VerdictInput


def evaluate(rows: list[Label], rules: Rules) -> dict:
    matrix = {actual.value: {guess.value: 0 for guess in Verdict} for actual in Verdict}
    for sample in rows:
        result = decide(sample.case, rules)
        matrix[sample.expected.value][result.verdict.value] += 1
    wrong_go = matrix[Verdict.NO_GO.value][Verdict.GO.value]
    correct = sum(matrix[label.value][label.value] for label in Verdict)
    return {"examples": len(rows), "agreement": correct / len(rows), "confusion_matrix": matrix,
            "go_on_human_no_go": wrong_go}


def tune(rows: list[Label], baseline: Rules) -> tuple[Rules, dict]:
    ids = [row.idea_id for row in rows]
    if len(ids) != len(set(ids)) or any(not all(name.strip() for name in row.labelled_by) for row in rows):
        raise ValueError("Use unique ideas and real reviewer names")
    calibration = [row for row in rows if row.partition == "calibration"]
    holdout = [row for row in rows if row.partition == "holdout"]
    if not calibration or not holdout or {row.expected for row in rows} != set(Verdict):
        raise ValueError("Provide a separate calibration/holdout split covering all verdict labels")
    best = baseline
    measured = evaluate(calibration, baseline)
    rank = (measured["go_on_human_no_go"], -measured["agreement"])
    for go_delta, no_delta, floor_delta, fit_shift in product((-5, 0, 5), (-5, 0, 5), (-0.5, 0, 0.5), (0, 5)):
        thresholds = Thresholds(
            T_go=baseline.thresholds.T_go + go_delta, T_no=baseline.thresholds.T_no + no_delta,
            floor=baseline.thresholds.floor + floor_delta,
        )
        weights = {goal: {**base, Dimension.FEASIBILITY: base[Dimension.FEASIBILITY] + fit_shift,
                          Dimension.COMPETITION: base[Dimension.COMPETITION] - fit_shift}
                   for goal, base in baseline.weights.items()}
        candidate = Rules(versions=baseline.versions, thresholds=thresholds, weights=weights)
        score = evaluate(calibration, candidate)
        candidate_rank = (score["go_on_human_no_go"], -score["agreement"])
        if candidate_rank < rank:
            best, rank = candidate, candidate_rank
    return best, {"before": evaluate(holdout, baseline), "after": evaluate(holdout, best)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path)
    args = parser.parse_args()
    raw = json.loads(args.labels.read_text(encoding="utf-8"))
    best, report = tune([Label.model_validate(item) for item in raw], load_rules())
    print(json.dumps({"candidate": best.model_dump(mode="json"), "holdout_metrics": report}, indent=2))
