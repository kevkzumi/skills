---
name: implement-spec
description: "Implement the result of /to-spec and /to-tickets in code."
disable-model-invocation: true
---

You have been provided a spec. This spec should have tickets associated with it, describing how to implement the spec.

The issue tracker should have been provided to you. If not, tell the user to run `/setup-matt-pocock-skills`.

The goal is the entire spec implemented on a single **integration branch**, with every ticket resolved the way the issue tracker closes work.

The tickets are not a list of steps. They are a **task graph** with blocking relationships between them. This means there is always a **frontier** of tickets which are ready to be grabbed.

Start every subagent with a fresh context window.

Communication to and from subagents should be sparse. Communicate primarily through **context pointers**: to the spec, tickets, research notes, and previous commits. Don't duplicate information already available via pointers.

**Implementer subagents** should be run in the background where possible for maximum concurrency.

## Steps

1. Read the spec and tickets to understand the task graph. Check that the tickets cover the parent spec's requirements and surface any gaps.

2. For a new run, create a dedicated integration worktree from the latest `main` by default. Honor an explicit base, and reuse the recorded integration worktree and baseline when resuming a run.

   - For the default base, fetch with `git fetch --no-tags <remote> refs/heads/main` and pin the commit from `git rev-parse --verify 'FETCH_HEAD^{commit}'`. Use the upstream remote configured for local `main`, falling back to `origin` or the sole remote. For a local-only repo, pin `refs/heads/main` directly. If the remote is ambiguous, the fetch fails, or the base is missing, report the problem before starting implementation.
   - Use `git worktree add -b <integration-branch> <new-worktree-path> <base-sha>`. Record the branch, path, and starting SHA. Run integration merges and validation there. Keep the invoking checkout and its local edits intact.

3. Optionally use an **exploration subagent** to explore the integration worktree or external documentation for the tickets. Save shared research notes outside the repo and give implementers their path.

4. Use a fresh **implementer subagent** for each ticket, each in its own worktree on its own branch. Each implementer subagent:
   - confirms its worktree is based on the integration branch before starting, and resets onto it if not;
   - calls the Skill tool with `tdd` to build the ticket;
   - commits the ticket implementation and reports its branch and relevant checks.

5. As each ticket finishes, pin the current integration tip and have a **merger subagent** bring the ticket branch up to date, resolve conflicts there, and run relevant checks. Take one ticket through review and merge at a time while other implementers keep building. From the ticket worktree, call the Skill tool with `code-review` using the pinned commit as the fixed point. Give the Standards and Spec reviewers the ticket diff and identify this ticket's acceptance criteria as the requirements. Supply the parent spec for context and keep sibling tickets outside the review scope.

6. Resolve findings on the ticket branch with a fresh **implementer subagent**. Commit fixes, rerun relevant checks, and review the updated ticket against the same fixed point. Once both axes are clear, have the merger fast-forward the integration branch to the reviewed commit and record the ticket's Standards and Spec outcomes. If the integration tip moved, synchronize and review the updated diff against the new tip before landing. An unresolved finding blocks the ticket and its dependents.

7. After the first reviewed merge, open a draft PR if requested or if the tracker closes work through PRs. Mark it as closing the spec and tickets. After each reviewed merge, start newly unblocked tickets. Once all tickets have landed, run the full relevant suite on the integration branch.

8. After the suite passes, start one fresh, read-only **Spec reviewer** in its own context window. Give it the full parent spec, the integration worktree, and the diff from the recorded starting SHA to the final commit. Have it check each parent requirement and trace the main user flows across issue boundaries, including agreement between producers and consumers. Ask for code or test evidence for missing, partial, or incorrect behavior. The final pass covers Spec only.

9. Route each confirmed gap through the issue workflow in steps 4 to 6 as a scoped fix. Rerun the suite and the final Spec review on the updated integration commit. Record the reviewed SHA and outcome. Hold delivery while validation is incomplete, findings remain open, or the integration tip differs from the reviewed commit.

10. When validation passes, mark the draft PR ready if one exists. Otherwise, resolve each ticket the way the issue tracker closes work and report the integration branch.

11. Clean up completed **implementer subagent** worktrees. Keep the integration worktree and report its path and branch.
