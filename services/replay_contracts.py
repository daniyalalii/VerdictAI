from services.contracts import Change, Contract, VerdictInput, VerdictResult


class RecordedRun(Contract):
    case: VerdictInput
    changes: list[Change]
    expected: VerdictResult
