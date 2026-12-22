---
name: implement-spec
description: "Implement the result of /to-spec and /to-tickets in code."
disable-model-invocation: true
---

You have been provided a spec. This spec should have tickets associated with it, describing how to implement the spec.

The issue tracker should have been provided to you. If not, tell the user to run `/setup-matt-pocock-skills`.

The goal is the entire spec implemented on a single **integration branch**, with every ticket resolved the way the issue tracker closes work.

The tickets are not a list of steps. They are a **task graph** with blocking relationships between them. This means there is always a **frontier** of tickets which are ready to be grabbed.

As coordinator, own the graph, worktrees, scheduling, validation records and tracker or PR updates. Start every subagent with a fresh context window. Delegate implementation, debugging, conflict resolution, merges and test execution. If a worker fails, identify the orchestration problem and dispatch a fresh replacement with pointers to the relevant work.

Communication to and from subagents should be sparse. Communicate primarily through **context pointers**: to the spec, tickets, research notes, and previous commits. Don't duplicate information already available via pointers.

**Implementer subagents** should be run in the background where possible for maximum concurrency.

## Steps

1. Read the spec and tickets to understand the task graph. Check coverage against the parent spec. Surface gaps and resolve contradictions before implementation.

2. For a new run, create a dedicated integration worktree from the latest `main` by default. Honor an explicit base, and reuse the recorded integration worktree and baseline when resuming a run.

   - For the default base, fetch with `git fetch --no-tags <remote> refs/heads/main` and pin the commit from `git rev-parse --verify 'FETCH_HEAD^{commit}'`. Use the upstream remote configured for local `main`, falling back to `origin` or the sole remote. For a local-only repo, pin `refs/heads/main` directly. If the remote is ambiguous, the fetch fails, or the base is missing, report the problem before starting implementation.
   - Use `git worktree add -b <integration-branch> <new-worktree-path> <base-sha>`. Record the branch, path, and starting SHA. Have the merger run integration merges and validation there. Keep the invoking checkout and its local edits intact.

3. Optionally use an **exploration subagent** to explore the integration worktree or external documentation for the tickets. Save shared research notes outside the repo and give implementers their path.

4. Use a fresh **implementer subagent** for each ticket, each in its own worktree on its own branch. Each implementer subagent:
   - uses the ticket's acceptance criteria as scope and the parent spec for context, excluding sibling tickets;
   - confirms its worktree is based on the integration branch before starting, and resets onto it if not;
   - inspects the closest existing workflow and its tests before adding a business rule, UI interaction or test helper. Reuse suitable code or extract what should change together, keeping workflow differences and independent test expectations explicit;
   - calls the Skill tool with `tdd` to build the ticket;
   - commits the ticket implementation and reports its branch and relevant checks.

5. As each ticket finishes, pin the current integration tip and have a **merger subagent** bring the ticket branch up to date, resolve conflicts there, and run relevant checks. Take one ticket through the **review round** and merge at a time while other implementers keep building. The review round runs once, in the ticket worktree, with the pinned commit as its fixed point. After each of its steps, note `git diff --shortstat <pinned commit> HEAD`.

   1. **Simplify.** Start a fresh **simplifier subagent** with the [simplifier brief](../code-review/references/simplifier.md), the pinned commit and write access. Note its outcome. Record the SHA about to be reviewed.
   2. **Review.** Call the Skill tool with `code-review` with `--committed-only` using the pinned commit as the fixed point. Give the Standards, Spec, and Reuse & Simplification reviewers the ticket diff and identify this ticket's acceptance criteria as the requirements. Supply the parent spec for context and keep sibling tickets outside the review scope. An incomplete review blocks the ticket and its dependents: stop and ask the user. With no findings, land the ticket.
   3. **Fix.** A fresh **implementer subagent** answers every finding under the [fixing rules](../code-review/references/fixing.md), reruns relevant checks and commits. If every answer is a disagreement, land the ticket.
   4. **Verify.** Start one fresh, read-only **verifier subagent** with the [verifier brief](../code-review/references/verifier.md), the three reports, the implementer's answers and the diff of the fixes. Retry it once if it fails, then stop and ask the user. With a clean report, land the ticket.
   5. **Final pass.** A fresh **implementer subagent** fixes only what the verifier reported, under the same fixing rules, keeps working until the relevant checks pass, and commits.

6. Have the merger fast-forward the integration branch to the ticket's last commit. If the integration tip moved since the pin, have the merger synchronize and rerun relevant checks. Tell the user that merge went unreviewed.

   Save a resumable record outside the ticket worktree before releasing it. Include the reviewed and landed SHAs, line counts, simplifier and reviewer outcomes, findings and resolutions, disagreements with reasons, verification outcome or reason for skipping, unresolved verifier findings and any unreviewed merge. Record only the count for dropped findings. Reuse these records on resume.

7. After the first ticket lands, open a draft PR only if requested or the tracker closes work through PRs. Retain closing references for the spec and every ticket. On resume, reuse the existing draft. After each merge, release newly unblocked tickets based on what landed. Once all tickets land, have the merger run the full relevant suite on the integration branch.

8. After the suite passes, run the review round once more over the integrated result, from the starting SHA, directly on the integration branch. The simplifier follows its brief's integrated-feature rule. Call the Skill tool with `code-review` and `--committed-only`. Supply the full parent spec, integration worktree, starting SHA and final commit so all three reviewers cover the combined result, including interactions across ticket boundaries. A fresh **implementer subagent** makes the fixes and the final pass on the integration branch. Save the same record as in step 6 for the integrated result.

9. Have the merger rerun the suite on the final integration commit. Record its SHA and validation results. Hold delivery while a required review is incomplete, the suite fails or the tip differs from the validated commit.

10. Report the outcomes from step 6 for each ticket and the integrated result. Deliver only after validation passes.

    - **No PR:** Resolve each ticket through the configured tracker and report the integration branch.
    - **Draft PR:** Call the Skill tool with "pr" to refresh the draft body with the delivered changes, evidence, tests, limitations and deviations. Preserve all closing references and human additions. Publish one consolidated review comment as described below. Confirm the body, comment and validated head before marking the PR ready. If an update fails, keep the draft and report the blocker.

11. Clean up completed **implementer subagent** worktrees. Keep the integration worktree and report its path and branch.

## Consolidated PR comment

Use a stable marker such as `<!-- implement-spec-review -->`. Find the coordinator's own marked comment on this PR and update it in place. Create it only if absent. Preserve unrelated comments.

Give each ticket and the integrated result a row with the reviewed SHA, simplifier outcome, Standards, Spec, Reuse & Simplification and verification outcomes. Distinguish clean, fixed, skipped and incomplete checks. Use expandable sections for material findings and resolutions, disagreements with reasons, unresolved verifier findings, dropped counts, line counts, any unreviewed merges and final validation results with the tested SHA. Keep dropped finding text out of the comment.
