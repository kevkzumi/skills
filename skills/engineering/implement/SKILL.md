---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it (and its spec, if any) from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

For a ticket, use its acceptance criteria as the implementation and review scope. Use the parent spec for intent, constraints and architecture. Leave sibling tickets out. Flag contradictions and resolve them with the user before starting. A direct spec or agreed plan supplies its own requirements.

Record the starting SHA before any edits. Identify pre-existing changes, including staged and untracked files. Keep unrelated work out of every edit, commit and review, including the simplifier's scope. Before adding a business rule, UI interaction or test helper, inspect the closest existing workflow and its tests. Reuse a suitable implementation or extract the shared part when both callers should change together. Keep workflow-specific behavior and independent test expectations explicit.

Call the Skill tool with "tdd" where possible, at pre-agreed seams.

Typecheck regularly and run focused tests while building. Commit the implementation to the current branch. Take it through one mandatory review round. After each step, record lines added and removed with `git diff --shortstat <starting SHA> HEAD`. Apply the same path exclusions as the review. If only part of a file belongs to the change, count just the in-scope hunks.

1. **Simplify.** Start a fresh-context subagent with the [simplifier brief](../code-review/references/simplifier.md), the starting commit, scoped diff, exclusions and write access. Note its outcome.
2. **Review.** Call the Skill tool with "code-review" with `--committed-only`, the starting SHA, requirements, parent context and exclusions. Cover every implementation commit since that SHA, including the simplifier's commit. If it reports an incomplete review, stop and ask the user. With no findings, go to the report.
3. **Fix.** Answer every finding under the [fixing rules](../code-review/references/fixing.md). Rerun the checks and commit fixes separately. If every answer is a disagreement, go to the report.
4. **Verify.** Start one fresh-context, read-only subagent with the [verifier brief](../code-review/references/verifier.md), the three reports, your answers and the diff of the fixes. Retry it once if it fails, then stop and ask the user. With a clean report, go to the report.
5. **Final pass.** Fix only what the verifier reported, under the same fixing rules. Run relevant checks and commit these fixes separately.

Before reporting on any completed path, run the full suite on the final commit. Hold delivery until it passes. Report the commits, the line counts after each step, the simplifier's outcome, each reviewer's outcome, the count of dropped findings, every disagreement, and each verifier finding left unresolved.
