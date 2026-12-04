import argparse
from pathlib import Path

from services.replay_contracts import RecordedRun
from services.verdict.engine import load_rules, with_what_if


def replay(recorded: RecordedRun) -> bool:
    rules = load_rules()
    goal = recorded.case.profile.goal
    rules = rules.model_copy(update={
        "versions": recorded.expected.versions, "thresholds": recorded.expected.thresholds,
        "weights": {**rules.weights, goal: recorded.expected.weights},
    })
    actual = with_what_if(recorded.case, rules, recorded.changes)
    expected = recorded.expected
    return (
        actual.verdict == expected.verdict and actual.gates == expected.gates and actual.score == expected.score
        and actual.confidence == expected.confidence and actual.sensitivity == expected.sensitivity
        and actual.what_would_make_go == expected.what_would_make_go
    )


if __name__ == "__main__":
    args = argparse.ArgumentParser(description="Replay the recorded deterministic decision inputs.")
    args.add_argument("recording", type=Path)
    recorded = RecordedRun.model_validate_json(args.parse_args().recording.read_text(encoding="utf-8"))
    if not replay(recorded):
        raise SystemExit("Replay diverged from the stored decision")
    print(f"Replayed {recorded.case.run_id}: {recorded.expected.verdict}")
