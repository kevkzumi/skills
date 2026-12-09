---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Record the starting commit and identify any pre-existing changes. Before adding a business rule, UI interaction or test helper, inspect the closest existing workflow and its tests. Reuse a suitable implementation or extract the shared part when both callers should change together. Keep workflow-specific behavior and independent test expectations explicit.

Call the Skill tool with "tdd" where possible, at pre-agreed seams.

Run typechecking regularly, single test files regularly, and the full test suite once at the end. Commit the implementation to the current branch.

Then take the change through one review round. After each step, note `git diff --shortstat <starting commit>`.

1. **Simplify.** Start a fresh-context subagent with the [simplifier brief](../code-review/references/simplifier.md), the starting commit and write access. Note its outcome.
2. **Review.** Call the Skill tool with "code-review" with the starting commit, requirements and the full change, identifying any pre-existing work outside the ticket. If it reports an incomplete review, stop and ask the user. With no findings, go to the report.
3. **Fix.** Answer every finding under the [fixing rules](../code-review/references/fixing.md). Rerun the checks and commit. If every answer is a disagreement, go to the report.
4. **Verify.** Start one fresh-context, read-only subagent with the [verifier brief](../code-review/references/verifier.md), the three reports, your answers and the diff of the fixes. Retry it once if it fails, then stop and ask the user. With a clean report, go to the report.
5. **Final pass.** Fix only what the verifier reported, under the same fixing rules. Run the full suite, keep working until it passes, and commit.

Report the commits, the line counts after each step, the simplifier's outcome, each reviewer's outcome, the count of dropped findings, every disagreement, and each verifier finding left unresolved.
