# Reuse & Simplification

Read the full change, then search the surrounding source and tests, including unchanged files, for the closest existing workflow and its helpers. Follow callers to understand which behavior should change together. In an integrated feature review, also compare implementations and tests introduced by different issues.

Look for duplicated business decisions, parallel UI interactions, repeated test setup or browser actions, and helpers that already do the job. Consider Duplicated Code, Repeated Switches and Shotgun Surgery when one decision has multiple owners. Check Speculative Generality and Middle Man when an abstraction adds complexity and a simpler existing path preserves behavior.

Own documented reuse and simplification rules. Cite the file and rule for a violation. Repository standards take precedence over smell heuristics, which are judgement calls. Skip checks already enforced by tooling.

For each finding, identify the affected locations, explain the shared behavior or responsibility, and describe the smallest practical simplification. For example, identify the keyboard action both tables implement and the existing handler both could call. Similar syntax alone is insufficient. Preserve workflow-specific differences, independently calculated test expectations, and historical fixtures that verify older formats. A clean report is valid. There is no line-reduction quota.
