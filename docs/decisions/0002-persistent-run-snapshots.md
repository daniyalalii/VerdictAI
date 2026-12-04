# ADR 0002 — Persist the profile with each idea version

**Status** Accepted for the implementation.

**Context** A student can edit a profile after receiving a verdict. Historical comparisons need the context under which each verdict was made.

**Options** Read the current profile when showing an old verdict, keep a revision table and join to it, or save the submitted profile snapshot with the idea version.

**Decision** Save a profile snapshot with each idea version and store rule versions, weights and thresholds with the verdict.

**Reasoning** History and comparisons remain interpretable after edits. A test changes the profile and verifies that version 1 retains the original hours.

**Consequences** Snapshots duplicate a small amount of profile data. Reads are restricted to the owning account and snapshots are excluded from progress logs.

**AI use** Codex drafted the implementation and decision record. Student review is pending.
