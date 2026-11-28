---
name: implement-spec-cross-review
description: "Implement a spec across parallel issues and review each issue through the other coding tool before merging."
disable-model-invocation: true
---

Implement the parent spec and its issue dependency graph on one **integration branch**. The coordinating author owns implementation, integration, fixes, and delivery. Start every subagent with a fresh context window. Each issue must pass external Standards and Spec review before it lands or unblocks dependent work.

This beta supports Codex and Claude Code coordinators. It requires Python 3.9+, Git, an authenticated opposite reviewer CLI, and a repo-backed installation. Resolve this skill's real directory through any symlink, then read the shared [handoff contract](../../../scripts/cross-review.md). Keep the complete fork checkout: its shared helper and existing review criteria are required. A copied skill folder is insufficient. Use this skill's `scripts/review.py` launcher for the commands below; it persists the required-parent-spec policy.

Where a harness lacks a literal Skill tool, read and apply the named model-invoked skill's `SKILL.md` through its available file tools. This fallback does not make user-only skills callable by another skill.

## Establish the task graph and baseline

1. Read the project's configured issue-tracker instructions before fetching the parent spec, its implementation issues, and blocking relationships. If no tracker is configured, tell the user to run `/setup-matt-pocock-skills`. Resolve missing issues, dependency cycles, and outside blockers before treating the graph as buildable. A missing parent spec blocks this workflow; Spec cannot be skipped.
2. Keep a local task graph with issue references, blockers, ownership, branches/worktrees, validation results, and integration status. An issue becomes **integrated** only when its reviewed commit is on the integration branch and its relevant checks pass. Tracker closure is a later delivery action. The **frontier** contains issues whose blockers are integrated, or whose already-completed external dependencies have been verified. Start independent frontier issues concurrently within available agent capacity; queue the rest. With one available agent, assign implementer and merger roles sequentially, retaining issue worktree isolation and dependency checks. If subagents are unavailable entirely, report the capability blocker. If unfinished issues remain but the frontier is empty, report the dependency blocker and preserve work.
3. Gather the full parent spec, issue requirements with source references, and applicable standards, including ancestor instructions and their referenced documents. For each issue, prepare a separate requirements file outside the repo. Identify the issue and its acceptance criteria as the scope of this review and include the full parent spec as context. Check that the issues together cover the parent requirements and surface any gaps. Requirements assigned to sibling issues belong to their own reviews.
4. For a new run, create a dedicated integration worktree from the latest `main` by default. Honor an explicit base, and reuse the recorded integration worktree and baseline when resuming a run.

   - For the default base, fetch with `git fetch --no-tags <remote> refs/heads/main` and pin the commit from `git rev-parse --verify 'FETCH_HEAD^{commit}'`. Use the upstream remote configured for local `main`, falling back to `origin` or the sole remote. For a local-only repo, pin `refs/heads/main` directly. If the remote is ambiguous, the fetch fails, or the base is missing, report the problem before starting implementation.
   - Use `git worktree add -b <integration-branch> <new-worktree-path> <base-sha>`. Record the branch, path, and starting SHA. Run integration merges and validation there. Keep the invoking checkout and its local edits intact.
   - If the request includes existing implementation commits outside the base, bring them into their owning issue branches for review.

## Build the frontier

5. Delegate each ready issue to an implementer subagent on its own branch and worktree based on the current integration tip. Give it the parent spec, issue, shared context pointers, owned files/responsibility, and validation expectations. Tell it that others are working concurrently and their changes must be preserved. Each implementer must:
   - Confirm the integration tip is an ancestor before starting; if its base is wrong, preserve existing work and create a correctly based worktree.
   - Call the Skill tool with "tdd" at appropriate, agreed seams and implement its assigned scope.
   - Merge the latest integration tip into its branch before reporting done, resolve conflicts, and rerun relevant validation.
   - Commit its issue implementation and report the commit, checks, remaining concerns, and recoverable work. Intermediate implementation and merge commits are allowed. Keep tracked issues unresolved for the coordinator's delivery gate.

## Review and merge each completed issue

6. Take one completed issue through review and landing at a time while other implementers keep building. Pin the current integration tip as the issue baseline and have a merger subagent merge it into the issue branch, resolve conflicts there, and rerun relevant checks. Finish with the entire candidate committed in a clean issue worktree.
7. Run this skill's launcher with `begin --repo <issue-worktree> --baseline <pinned-tip> --session <issue-session>`, the verified coordinating `--author`, and any requested `--reviewer-model`. Use a distinct external session directory for each issue. Pause edits to this worktree and run `review` with the issue's requirements file and all standards sources. The opposite CLI reviews the entire issue diff, including conflict resolutions. Retain separate Standards and Spec reports.
8. Follow the handoff's assessment and failure rules for this issue. For accepted findings, fix, commit, validate, record the assessment with `assess`, and request fresh review in the same session. Each issue has at most three launched rounds including failed or stale attempts. Preserve its session and counter on a blocker.
9. Immediately before landing, require a clean issue worktree, passing checks and `gate` returning `allowed: true` for its current commit. Confirm the integration tip still equals the pinned baseline, then fast-forward to that exact reviewed commit. An unexpected tip change blocks landing until reconciled with the reviewed history. Record the issue, baseline, reviewed commit, session and both outcomes. Validate the combined state, mark the issue integrated, and start newly ready issues. Open a draft PR after the first merge if requested or required by the tracker, including the spec and issue closing references.

## Gate delivery and preserve work

10. Once every required issue has landed, run the full relevant suite on the integration branch. Before each delivery action, confirm the integration worktree is clean and verify that the recorded baseline-to-reviewed-commit pairs form an unbroken sequence from the starting commit to the current integration tip. Recheck each issue's gate in its retained worktree with its original inputs. An uncovered change, a failed gate or failed validation blocks delivery.
11. On a blocker, keep the PR in draft, tracked work unresolved, integration branch intact, and all recoverable worktrees and review artifacts. Report the branch, integrated and pending issues, separate axis outcomes, rounds, findings, disagreements, validation, and the blocker. This is an incomplete run, not spec completion. Cleanup must not discard unfinished or unrelated work.
12. On success, follow the configured tracker completion workflow: mark the draft PR ready when PR merging resolves the work, or resolve the spec and issues through the configured direct workflow. A ready PR is not a merged PR; report its actual state. Report the integration branch, validation, each issue's separate review outcomes, reviewer identities, rounds completed, resolved and remaining findings, and any untested live behavior. If a delivery action fails, preserve the remaining work and report partial delivery accurately.
13. Clean up only completed implementer worktrees whose commits are reachable from the integration branch and whose tracked, untracked, and ignored files contain no recoverable work. Check for running agents first. Use ordinary `git worktree remove` without force; preserve any worktree that cannot be proven safe. Retain the integration worktree, branch and review artifacts. Report the integration path and any other retained worktrees.
