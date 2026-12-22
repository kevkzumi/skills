---
"mattpocock-skills": patch
---

`implement`, `implement-spec` and the two cross-review betas replace their review-and-fix loop with one **review round**: a simplifier deletes dead and duplicate code from the change, the three reviewers report once, the implementer fixes each finding with the smallest change or disagrees, one verifier checks the fixes, and a final pass handles only what the verifier reports. Disagreements and anything still open go into the closing report instead of blocking the run. An incomplete required review or a failing final suite blocks delivery.

Spec and Reuse & Simplification reviewers now report only what the change introduced. Every finding carries a severity of low, medium or high, and a low Reuse & Simplification finding is listed only when it removes more lines than it adds. `code-review` applies the same rule when run on its own.

The cross-review helper replaces its three-round commands with `record`, `review`, `assess`, `verify` and `gate`, retries a failed reviewer once, and records lines added and removed after each step. Standards and Spec findings must include a location and a recommended fix. Sessions created by the earlier helper cannot be continued. [ADR 0003](../.agents/adr/0003-one-review-round-with-a-simplifier-and-a-verifier.md) records the reasoning.
