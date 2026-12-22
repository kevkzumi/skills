---
name: code-review
description: "Review a branch, PR or work in progress against a fixed point with independent Standards, Spec, and Reuse & Simplification reviewers."
---

Review the full change with three independent, read-only subagents. Start each with a fresh context window.

The issue tracker should have been provided to you. If not, tell the user to run `/setup-matt-pocock-skills`.

## Process

### 1. Pin the fixed point

Resolve the supplied commit, branch, tag or revision to a commit SHA and pin the current HEAD. Ask for the fixed point if missing. List commits with `git log <fixed-point>..<head> --oneline`. Capture the scoped change once for all reviewers. If HEAD moves during capture, stop and confirm the review target.

- By default, use `git diff --merge-base <fixed-point>` for the net change through the working tree, including staged and unstaged edits. Include non-ignored untracked files from `git ls-files --others --exclude-standard`. Read new files in full.
- With `--committed-only`, use `git diff <fixed-point>...<head>` and read source, tests and repository guidance at the pinned HEAD. Ignore the index, working edits and untracked files.
- In either mode, exclude unrelated paths or hunks identified by the user or calling workflow. Preserve the working tree. If ownership is unclear, clarify the boundary before dispatch.

For implementation reviews, use the supplied starting SHA and cover all in-scope commits including simplifier changes. Stop before dispatch on an invalid ref or an empty standalone change after exclusions. For integrated validation, check the resulting source against the parent spec even when the net diff is empty.

### 2. Identify the spec source

Use the requirements supplied by the calling implementation workflow. For an integrated feature this is the full parent spec. Otherwise, when the requirements are unknown, look for the originating spec in this order.

1. Issue references in the commit messages (`#123`, `Closes #45`, GitLab `!67`, etc.), fetched via the workflow in the tracker doc.
2. A path the user passed as an argument.
3. A spec file under `docs/`, `specs/`, or `.scratch/` matching the branch name or feature.
4. If nothing is found, ask the user where the spec is. If they say there isn't one, the **Spec** sub-agent will skip and report "no spec available".

### 3. Identify the standards sources

Search the repo for every file that documents how code should be written. When `CODING_STANDARDS.md` or `CONTRIBUTING.md` exists, it must be on the list.

### 4. Dispatch the reviewers

Launch one subagent per brief in parallel. Give each the scoped change, commit list, exclusions, review mode, requirements and read-only access to the corresponding source and tests. For an issue, supply its acceptance criteria as requirements and its parent spec as context. Exclude sibling issues.

Keep each report concise and proportional to the findings. Include every actionable finding with severity (low, medium or high), location, evidence and recommended resolution. Avoid repetition. Never omit a finding to meet a length target. Retry a failed or incomplete reviewer once.

| Reviewer | Include in its prompt |
| --- | --- |
| Standards | The [Standards brief](references/standards.md) and the standards sources from step 3 |
| Spec | The [Spec brief](references/spec.md) and the originating requirements |
| Reuse & Simplification | The [Reuse & Simplification brief](references/reuse.md) and the standards sources from step 3, including applicable reuse rules |

Skip only Spec when the user has confirmed there is no spec. A full-spec implementation requires its parent spec.

### 5. Report each outcome

Drop every Reuse & Simplification finding rated low unless its simplification removes more lines than it adds. Give the count of dropped findings and leave their text out.

Present separate reports under `## Standards`, `## Spec`, and `## Reuse & Simplification`. Preserve each reviewer's remaining findings, references and judgement. End with the finding count and worst issue within each axis. Record a confirmed Spec skip explicitly. Report a missing, failed or incomplete required review as incomplete, never as clean.
