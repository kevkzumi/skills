# External review handoff

This shared contract separates authoring from reviewer execution. Run the linked skill's `scripts/review.py` with Python 3.9+, or this checkout's `scripts/cross-review.py` directly. Resolve symlinks before locating the checkout. Keep the complete fork checkout: shared code and existing `code-review` criteria live outside the beta skill folders. Dependencies are Python's standard library, Git, and the authenticated opposite tool's CLI.

## Begin a review session

```text
python3 <entrypoint> begin --repo <project> --session <new-external-directory> --author codex
```

Choose a dedicated, initially absent directory outside the project. Record its path and keep using that session for the whole review of that piece of work, including fixes. For single-work implementation, begin before editing. For spec coordination, begin each issue session on its committed candidate and the final session on the integrated result. The verified authoring tool determines the reviewer: Codex uses Claude Code; Claude Code uses Codex. Environment markers can detect the author; `--author` is an explicit statement of the verified coordinating tool when markers are absent. Conflicting markers or unsupported contexts block execution. It never selects a same-tool fallback.

The reviewer uses its configured default model unless the user requests an override; then add `--reviewer-model <model>` to `begin`. The preference persists across rounds. Requested and resolved model identities are reported separately; unavailable requested models block review.

An existing commit is required. With a clean start, ownership defaults to all implementation changes. For narrower ownership, or any dirty start, repeat `--path <repo-relative-file-or-directory>` for the owned scope. Paths overlapping pre-existing dirty work are rejected. Preserve that work; a later change to an initially dirty path is ambiguous and blocks review. Unrelated paths outside explicit ownership stay outside review and commits. An optional `--baseline <ancestor-commit>` pins the start of the implementation diff. Unresolved merges, submodules, and hidden assume-unchanged or skip-worktree entries are unsupported.

## Review after validation

```text
python3 <entrypoint> review --session <directory> --spec <resolved-spec-file> --standards <rules-file> --standards <other-rules-file>
```

Fetch external issues first and save their full requirements with references to a temporary spec file. Include applicable ancestor instructions and every documented standard, following their references. Standards sources are explicit because automatic instruction discovery is disabled. For single-work implementation only, if the user confirms there is no spec, use `--no-spec-reason <confirmation-and-reason>`; the result records a skip. Spec coordination requires its parent spec. Empty specs or skip reasons fail. The requirements, standards, and skip policy stay fixed throughout this workflow. Keep their source files available: changes to their contents invalidate completion, including changes after review.

Pause author edits until review finishes. Each reviewer receives the frozen source export and full diff from the session baseline, with criteria for its assigned axis. The export covers committed, staged, unstaged, and nonignored untracked implementation files. Stage ignored files explicitly when they belong to the implementation. Symlinks become their target text, never links outside the export. Author edits during review invalidate its completion result.

Claude disables ordinary inherited customizations, hooks, integrations, permission prompts, skill invocation, and session persistence; its built-in tools are limited to Read, Glob, and Grep. Codex uses a read-only sandbox, no approval prompts, ephemeral execution, and disabled integrations, hooks, plugins, and automatic instruction discovery. Admin-managed policy still applies. If inherited or managed behavior cannot be constrained, stop until an isolated environment enforces read-only review. Never weaken restrictions to make a launch succeed.

Each process defaults to a 600-second timeout; `--timeout` accepts positive seconds up to 3600. A timeout terminates its process group. Raw inputs, stdout, stderr, and results remain in the session directory. `resolved_models` contains verified CLI metadata when available; an empty list means unknown. Do not infer the resolved model from the requested selection.

The helper reads the same [reviewer briefs](../skills/engineering/code-review/references) as ordinary code review. The structured axes are `standards`, `spec` and `reuse`. Standards and Reuse & Simplification receive the supplied standards sources. The reuse report identifies affected locations in `reference`, explains the shared responsibility in `description`, cites supporting `evidence`, and records the smallest practical change in `simplification`. Every report must identify its axis, completeness, consistent verdict, and evidence and references for each finding. Keep all three reports distinct when presenting results. Invalid output, nonzero exits, missing CLIs, authentication/model errors, or timeouts block this workflow and preserve available reports.

## Assess findings and repeat

The author performs all fixes and validation. Reviewers stay read-only. After reviewing every finding, write a JSON list containing one assessment for each current finding, identified by its `axis` and zero-based `index` within that axis's findings list:

```json
[
  {"axis": "spec", "index": 0, "resolution": "fixed", "explanation": "Implemented the missing behavior and ran its regression check."}
]
```

```text
python3 <entrypoint> assess --session <directory> --assessments <assessment-file>
```

Use `fixed` only after the author makes and validates the accepted fix. Use `disagree` with an evidence-based explanation for a finding the author disputes. Every finding must be assessed exactly once. An unresolved disagreement stops this workflow; present it to the user. An assessment always leaves completion blocked until external review verifies the updated work.

When every finding is fixed, repeat `review` with the same spec and standards. Each round exports fresh inputs covering the entire implementation and gives each axis its own previous report and author assessments. The helper permits at most three rounds total, including the initial review. It counts launched attempts, so failed or stale attempts cannot create unlimited retries. An execution failure stops the workflow; the author must report it instead of retrying silently or substituting reviewers. Preserve the existing session and counter; never begin a replacement session merely to bypass a blocker or the round limit.

Results expose rounds started and completed, resolved and remaining findings, disagreements, separate reports, and blockers. Use these in the end-of-run report. A failed axis cannot clear its previous findings. After three rounds, unresolved findings block completion and must be presented to the user. The helper serializes commands for a session; after an interrupted process, inspect the session and confirm no process is running before removing a stale lock. Preserve incomplete review as blocked.

After the user explicitly authorizes resuming a repaired execution failure, record that authorization in the same session:

```text
python3 <entrypoint> resume --session <directory> --reason "User authorization and repaired execution blocker"
```

This records the reason, time, and prior blocker without launching reviewers. It preserves the original baseline, requirements, failed round, remaining findings, and three-round limit. Its exit status remains 2 because completion is still blocked. Run `review` separately using the unchanged requirements; assess retained findings first if requested. Ordinary resumption cannot clear disagreement blockers. Another execution failure again requires stopping and reporting the blocker.

If the user explicitly asks to continue review to resolve reported disagreements, first record honest `disagree` assessments with evidence. Then authorize reconsideration in the same session:

```text
python3 <entrypoint> resume --session <directory> --reconsider-disagreements --reason "User authorization to have reviewers reconsider the recorded evidence"
```

This preserves the assessments in the resumption audit and sends them to the next reviewers alongside the prior findings. It authorizes another review, not delivery: the gate remains blocked until fresh external review clears every finding. Do not relabel disagreements as fixed to continue. Neither form of resumption resets or extends the three-round limit.

## Gate completion

```text
python3 <entrypoint> gate --session <directory>
```

Exit 0 and `allowed: true` mean the current implementation still matches a completed clean review, with any explicit Spec skip recorded. Exit 2 or `allowed: false` blocks completion. A later failed review revokes an earlier pass. Historical two-reviewer and Spec-only reports remain readable in their original round artifacts. The current gate requires all three outcomes. Review an older session again within its remaining budget before relying on it for delivery. The helper never commits, publishes, or closes issues. Validation and the final action remain the author's responsibility.

For a single-work final commit, use the returned `scope.commit_paths` as exact arguments to `git --literal-pathspecs add -- <paths>`, recheck `gate`, then `git --literal-pathspecs commit --only -m <message> -- <paths>` without further content edits. This excludes unrelated staged work. An empty `commit_paths` means no final content commit is needed. Do not interpolate raw paths into shell code or use broad staging commands. Any subsequent edits require fresh review within the same round budget.

For spec coordination, use one session per issue. After bringing the committed issue branch up to date with the integration tip, run `begin` on its clean worktree with that tip's SHA as `--baseline`. Supply the issue's acceptance criteria as the review scope and the full parent spec as context. Commit fixes before re-review. The session's three-round budget applies to that issue.

The `implement-spec-cross-review` launcher adds `--require-spec` at `begin`, persisting a policy that rejects a missing-parent-spec skip. Direct shared-helper callers can set the same flag. Run `gate` before fast-forwarding integration from the pinned baseline to the reviewed issue commit. Keep each session and worktree available through delivery so the coordinator can verify all issue gates, the reviewed commit sequence and final validation. A blocker preserves the draft PR, open work, integration branch and recoverable worktrees.

For final validation of a full spec, begin a separate session in the clean integration worktree with `--final-spec --baseline <original-starting-sha>`. Run `review --session <final-session> --spec <full-parent-spec-file> --standards <rules-file>`. Repeat `--standards` for each applicable source. This session runs all three external reviewers over the entire integration range, with the parent spec required. The frozen export includes the integration commit subjects and changed paths to help reviewers trace behavior across issues. Its own findings, assessments, round limit and gate apply through delivery. If a fix is needed, review its issue diff first, integrate it, and repeat final validation in the original final session.

## Verification

Run `python3 -m unittest discover -s scripts/tests -v` from the fork checkout. Tests exercise complete handoffs with temporary Git repositories and stand-in CLIs, covering concurrent processes, capabilities, routing, scope, fix loops, skips, and blocked completion. Stand-ins validate launch configuration; they do not prove real CLI enforcement or authentication compatibility. Report live smoke results separately.
