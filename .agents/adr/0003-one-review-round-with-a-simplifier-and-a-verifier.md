# One review round, with a simplifier before it and a verifier after it

The implementation skills used to review, fix and review again: until all three reviewers came back clean in `implement` and `implement-spec`, and for up to three rounds in the cross-review betas. Any finding of any severity blocked completion, and a disagreement stopped the run for the user.

An audit of the Reuse & Simplification reviewer on 2026-12-08 covered 113 runs and 100 findings from four projects on two machines. Every finding was checked against the frozen source it was raised on, and each fix was traced through the next round's diff.

- **The loop fed itself.** On the largest project, 30 of the 44 findings raised in rounds two and three targeted code written by the previous round's fix. About 22 of 88 traced fixes drew a later finding or caused a side effect, including one behavior regression.
- **The loop grew the change.** Across that project's ten issue sessions the diff went from 26,974 added lines at round one to 36,305 at round three (+35%). The reuse fixes themselves netted to roughly zero (2,320 lines added, 2,440 removed), so the growth came from fixing findings in general.
- **The loop did not converge.** Reuse still had findings in the final round of nine of those ten sessions, and most of them landed on a user override.
- **Findings were accurate but mostly minor.** 94 of 100 were correct as stated, yet 50 were trivial or made things worse when acted on, and only 3 material findings were unique to this reviewer.
- **Severity predicted value, not line savings.** On the largest project, which produced 78 of the findings, 38 of the 40 trivial or negative ones were rated low and 6 of the 7 material ones were rated medium or high. But of its 57 low findings, 26 removed lines (716 in total) and 25 added them (192).
- **Deletion was where lines were saved.** Four findings removed 693 lines of redundant fixtures and assertions. Extracting shared helpers grew production code by 170 lines. Blind re-reviews of two changes the reviewer had called clean each found four or five more removable items.

## Decision

Every implementation skill takes a change through one **review round**:

1. A **simplifier**, a fresh-context subagent of the author's tool with write access, deletes and inlines code that has no caller or no effect, inside the change's own diff. It adds no abstraction, commits separately, and backs out if a check fails. It runs once.
2. The Standards, Spec, and Reuse & Simplification reviewers report once.
3. The author fixes each finding with the smallest change, or disagrees with a written reason.
4. One read-only **verifier** reports only findings marked fixed that are still present, and behavior a fix broke. It accepts every disagreement.
5. A **final pass** handles only what the verifier reported. The test suite is its gate.

Disagreements, dropped findings and anything unresolved after the final pass go into the closing report. Only a reviewer or verifier that fails to report, after one automatic retry, stops the run.

Spec and Reuse & Simplification reviewers report only what the change introduced. A low-severity reuse finding is a **dropped finding**, recorded but never sent to the author, unless its simplification removes more lines than it adds. The reviewer reports everything and the workflow applies the rule, so the record stays complete for the next audit. Each run records lines added and removed after every step.

In the spec skills the round runs per issue, then once over the integrated result with fixes made directly on the integration branch.

## Consequences

- The final pass lands without a reviewer reading it. This is the price of a round that always ends.
- An issue no longer waits on its findings, so an unresolved one can reach the integration branch. The closing report is where the user catches it.
- The author can dismiss any finding by disagreeing, including a high-severity Spec finding. In the audit authors disputed 3 of 100 findings and the reviewer was wrong in all three.
- The simplifier's proof of unchanged behavior is the test suite, so it is skipped where no checks can run.
- The "removes lines" label on a reuse finding is the reviewer's claim. The recorded line count of the fix step shows afterwards whether it held.

## Left out

- **The Standards brief is unchanged.** Its smell baseline was not audited, and a per-project standards review may replace it.
- **No pause on growth.** Line counts are recorded; a trip-wire can be added if they call for one.
- **The reviewer's model is still whatever the other tool is configured to use.**
