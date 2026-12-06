# ADR 0003 — Explicit synthetic replay

**Status** Accepted for development.

**Context** Course grading requires live public evidence and a fine-tuned scorer. Tests also need a repeatable, offline example while those dependencies are being built.

**Options** Use a synthetic corpus for all inputs, require live services for every test, or provide a separate, explicit replay for the worked example.

**Decision** Keep the synthetic worked example behind a development feature flag and label its evidence and scores in the interface. With no retrieved evidence, ordinary validation abstains.

**Reasoning** A fixed replay isolates engine regressions and demonstrates how changing the saved team size affects the same case.

**Consequences** Replay results are development evidence. Grading the public-evidence and model paths requires the planned ingestion, training and deployment work.

**AI use** Codex drafted the replay and decision record. Student review is pending.
