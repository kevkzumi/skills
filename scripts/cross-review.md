# External review handoff

This shared contract separates authoring from reviewer execution. Run the linked skill's `scripts/review.py` with Python 3.9+, or this checkout's `scripts/cross-review.py` directly. Resolve symlinks before locating the checkout. Keep the complete fork checkout: shared code and existing `code-review` criteria live outside the beta skill folders. Dependencies are Python's standard library, Git, and the authenticated opposite tool's CLI.

## Begin a review session

```text
python3 <entrypoint> begin --repo <project> --session <new-external-directory> --author codex
```

Choose a dedicated, initially absent directory outside the project. Record its path and keep using that session for the whole workflow on that piece of work, including fixes. For single-work implementation, begin before editing. For spec coordination, begin each issue session on its committed candidate and the final session on the integrated result. The verified authoring tool determines the reviewer: Codex uses Claude Code; Claude Code uses Codex. Environment markers can detect the author; `--author` is an explicit statement of the verified coordinating tool when markers are absent. Conflicting markers or unsupported contexts block execution. It never selects a same-tool fallback.

The reviewer uses its configured default model unless the user requests an override; then add `--reviewer-model <model>` to `begin`. The preference covers the reviewers and the verifier. Requested and resolved model identities are reported separately; unavailable requested models block review.

An existing commit is required. With a clean start, ownership defaults to all implementation changes. For narrower ownership, or any dirty start, repeat `--path <repo-relative-file-or-directory>` for the owned scope. Paths overlapping pre-existing dirty work are rejected. Preserve that work; a later change to an initially dirty path is ambiguous and blocks review. Unrelated paths outside explicit ownership stay outside review and commits. An optional `--baseline <ancestor-commit>` pins the start of the implementation diff. Unresolved merges, submodules, and hidden assume-unchanged or skip-worktree entries are unsupported.

## The workflow

One session takes one piece of work through these steps, in order. The helper refuses a command that is out of order and names the next one in `next`.

| Step | Who acts | Command |
| --- | --- | --- |
| Implement | Author | `record --step implement` |
| Simplify | A fresh-context subagent of the author's tool | `record --step simplify --outcome <outcome>` |
| Review, one round | Three external reviewers | `review` |
| Fix | Author | `assess` |
| Verify | One external verifier | `verify` |
| Final pass | Author | `assess` |
| Complete | Author | `gate` |

Empty steps are skipped: a review with no findings completes the workflow, and so does a clean verifier. Reviewers and the verifier stay read-only. The author's tool performs every edit.

## Record the implement and simplify steps

```text
python3 <entrypoint> record --session <directory> --step implement
python3 <entrypoint> record --session <directory> --step simplify --outcome simplified
```

Commit the implementation and validate it before recording the implement step. Then start a fresh-context subagent of the authoring tool with the [simplifier brief](../skills/engineering/code-review/references/simplifier.md) and write access, and record what it reports:

| Outcome | Meaning | Also required |
| --- | --- | --- |
| `simplified` | It committed a removal and the checks still pass | The implementation differs from the implement step |
| `unchanged` | Nothing qualified for removal | |
| `reverted` | A check failed afterwards and its edits were restored | `--reason` |
| `skipped` | The project has no runnable checks | `--reason` |

Each record stores lines added and removed since the baseline and since the previous step, with test and fixture paths counted separately by a path heuristic. Review cannot start until both steps are recorded.

## Review, one round

```text
python3 <entrypoint> review --session <directory> --spec <resolved-spec-file> --standards <rules-file> --standards <other-rules-file>
```

Fetch external issues first and save their full requirements with references to a temporary spec file. Include applicable ancestor instructions and every documented standard, following their references. Standards sources are explicit because automatic instruction discovery is disabled. For single-work implementation only, if the user confirms there is no spec, use `--no-spec-reason <confirmation-and-reason>`; the result records a skip. Spec coordination requires its parent spec. Empty specs or skip reasons fail. The requirements, standards, and skip policy stay fixed throughout this workflow. Keep their source files available: changes to their contents invalidate completion, including changes after review.

Pause author edits until review finishes. Each reviewer receives the frozen source export and full diff from the session baseline, with criteria for its assigned axis. The export covers committed, staged, unstaged, and nonignored untracked implementation files. Stage ignored files explicitly when they belong to the implementation. Symlinks become their target text, never links outside the export. An author edit during review makes its reports stale; run `review` again.

Claude disables ordinary inherited customizations, hooks, integrations, permission prompts, skill invocation, and session persistence; its built-in tools are limited to Read, Glob, and Grep. Codex uses a read-only sandbox, no approval prompts, ephemeral execution, and disabled integrations, hooks, plugins, and automatic instruction discovery. Admin-managed policy still applies. If inherited or managed behavior cannot be constrained, stop until an isolated environment enforces read-only review. Never weaken restrictions to make a launch succeed.

Each process defaults to a 600-second timeout; `--timeout` accepts positive seconds up to 3600. A timeout terminates its process group. Raw inputs, stdout, stderr, and results remain in the session directory. `resolved_models` contains verified CLI metadata when available; an empty list means unknown. Do not infer the resolved model from the requested selection.

The helper reads the same [reviewer briefs](../skills/engineering/code-review/references) as ordinary code review. The structured axes are `standards`, `spec` and `reuse`. Standards and Reuse & Simplification receive the supplied standards sources. Every finding carries a `severity` of `low`, `medium` or `high`, with `description`, `evidence` and `reference`. Standards and Spec findings also require a nonempty `location` (path and line, or the missing path) and `recommendation` (the proposed fix). A reuse finding gives locations in `reference` and records the smallest practical change in `simplification` and whether that change `removes`, `adds` or is `neutral` on lines in `line_effect`. Keep all three reports distinct when presenting results.

The single round runs once. After it completes, `review` refuses to launch again.

### Dropped findings

A low-severity reuse finding reaches the author only when its `line_effect` is `removes`. The helper drops the others: it writes them to `dropped-findings.json` in the session directory and reports only their count. Give the user that count and path in the end-of-run report. Leave dropped findings unread and unfixed.

### Failed reviewers

The helper retries a reviewer that fails, times out or returns an invalid report once, on its own. A second failure stops the workflow: report it to the user instead of retrying or substituting a reviewer. After the user explicitly authorizes resuming a repaired failure, record that authorization in the same session:

```text
python3 <entrypoint> resume --session <directory> --reason "User authorization and the repaired execution blocker"
```

This records the reason, time and prior blocker without launching anything, and its exit status stays 2. Run `review` or `verify` again with the unchanged requirements. Each stage allows three launches in total, counting failed and stale ones. Preserve the session and its counter; never begin a replacement session to get past a blocker.

## Fix and assess

Answer every finding the review sent, following the [fixing rules](../skills/engineering/code-review/references/fixing.md). Make and validate the accepted fixes, then write a JSON list with one assessment for each finding, identified by its `axis` and zero-based `index` in that axis's findings list as the helper returned it:

```json
[
  {"axis": "spec", "index": 0, "resolution": "fixed", "explanation": "Implemented the missing behavior and ran its regression check."},
  {"axis": "reuse", "index": 0, "resolution": "disagree", "explanation": "The two tables advance rows under different rules, cited at weighing.py:40."}
]
```

```text
python3 <entrypoint> assess --session <directory> --assessments <assessment-file>
```

Use `fixed` only after making and validating the fix. Use `disagree` with an evidence-based explanation. A disagreement is accepted as recorded: it never blocks, no reviewer argues it again, and the end-of-run report lists it for the user. When every finding is a disagreement and the implementation is unchanged, the workflow completes here.

## Verify

```text
python3 <entrypoint> verify --session <directory>
```

One external verifier receives the findings with the author's assessments, the diff of the fixes as `fix.patch`, and a fresh frozen export, under the [verifier brief](../skills/engineering/code-review/references/verifier.md). It reports two kinds of finding: `unresolved`, for a finding assessed `fixed` that the code still exhibits, and `regression`, for behavior a fix broke. The helper sets aside any report against a disagreement. Pause edits while it runs. A clean verifier completes the workflow. The retry and resume rules for failed reviewers apply to it.

## Final pass

Fix only what the verifier reported, under the same fixing rules, and validate. Then answer each verifier finding with `assess`, using `"axis": "verify"` and a resolution of `fixed`, `disagree` or `unresolved`. This completes the workflow: no reviewer checks the final pass, so validation is its gate. If validation later demands more work, finish it and run the same `assess` again to record the new state. The end-of-run report lists every verifier finding not answered `fixed`.

## Gate completion

```text
python3 <entrypoint> gate --session <directory>
```

Exit 0 and `allowed: true` mean the workflow completed for exactly the current implementation, with any explicit Spec skip recorded. Exit 2 or `allowed: false` blocks completion and `error` says why. A change after the workflow completed blocks the gate: record a final pass again with `assess`, and report any other change to the user. The helper never commits, publishes, or closes issues. Validation and the final action remain the author's responsibility.

Every result carries what the end-of-run report needs: the three `reviews`, `dropped`, `disagreements`, the verifier's findings in `verification`, the `unresolved` ones, and `measurements` for each step.

For a single-work final commit, use the returned `scope.commit_paths` as exact arguments to `git --literal-pathspecs add -- <paths>`, recheck `gate`, then `git --literal-pathspecs commit --only -m <message> -- <paths>` without further content edits. This excludes unrelated staged work. An empty `commit_paths` means no final content commit is needed. Do not interpolate raw paths into shell code or use broad staging commands.

For spec coordination, use one session per issue. After bringing the committed issue branch up to date with the integration tip, run `begin` on its clean worktree with that tip's SHA as `--baseline`. Supply the issue's acceptance criteria as the review scope and the full parent spec as context. Commit the simplifier's removal, the fixes and the final pass before the command that follows each.

The `implement-spec-cross-review` launcher adds `--require-spec` at `begin`, persisting a policy that rejects a missing-parent-spec skip. Direct shared-helper callers can set the same flag. Run `gate` before fast-forwarding integration from the pinned baseline to the issue's final commit. Keep each session and worktree available through delivery so the coordinator can verify all issue gates, the commit sequence and final validation. A blocker preserves the draft PR, open work, integration branch and recoverable worktrees.

For the integrated result of a full spec, begin a separate session in the clean integration worktree with `--final-spec --baseline <original-starting-sha>` and take it through the same workflow. The simplifier looks only for code that two issues each added. Run `review --session <final-session> --spec <full-parent-spec-file> --standards <rules-file>`, repeating `--standards` for each applicable source. All three reviewers cover the entire integration range, with the parent spec required. The frozen export includes the integration commit subjects and changed paths to help reviewers trace behavior across issues. Make its fixes and final pass directly on the integration branch.

## Verification

Run `python3 -m unittest discover -s scripts/tests -v` from the fork checkout. Tests exercise complete handoffs with temporary Git repositories and stand-in CLIs, covering concurrent processes, capabilities, routing, scope, step records, dropped findings, verification, the final pass, skips, and blocked completion. Stand-ins validate launch configuration; they do not prove real CLI enforcement or authentication compatibility. Report live smoke results separately.
