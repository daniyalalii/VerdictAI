# ADR 0001 — Deterministic verdicts

**Status** Accepted for the implementation.

**Context** Project.pdf §5 requires an explainable and repeatable verdict computed from grounded scores, the student profile and versioned policy.

**Options** Let agents propose verdicts or restrict agents to evidence and scores and compute verdicts in code.

**Decision** M11 takes validated JSON, applies ordered hard gates and computes the verdict in pure code. Weight perturbations redistribute proportionally. Score perturbations target the least confident dimension, resolving ties by dimension order. An abstention stays missing. Use total team person-hours to compare effort.

**Reasoning** A pure engine makes gate order, overlapping thresholds and sensitivity auditable and testable. The worked example’s feasibility perturbation reproduces its flip. With Learning least confident, lowering Learning by one can still flip the 73.5 revision.

**Consequences** Reruns must pin rule and profile versions. M11 relies on upstream evidence and human-validated tuning inputs. Hypothetical changes require a later scored rerun.

**AI use** Codex drafted the implementation, record and tests. Student review is pending.
