---
name: code-review
description: "Review a branch, PR or work in progress against a fixed point with independent Standards, Spec, and Reuse & Simplification reviewers."
---

Review the full change with three independent, read-only subagents. Start each with a fresh context window.

The issue tracker should have been provided to you. If not, tell the user to run `/setup-matt-pocock-skills`.

## Process

### 1. Pin the fixed point

Whatever the user said is the fixed point (a commit SHA, branch name, tag, `main`, `HEAD~5`, etc.). If they didn't specify one, ask for it.

Capture the diff command once: `git diff <fixed-point>...HEAD` (three-dot, so the comparison is against the merge-base). Also note the list of commits via `git log <fixed-point>..HEAD --oneline`.

For pre-commit review, use the supplied starting commit and compare the candidate working files against it. Include owned staged, unstaged and untracked changes, along with any intermediate commits. Read new files in full. Confirm the fixed point resolves and there is a change to review. For final integrated validation, review the resulting source against the parent requirements even if the net diff is empty.

### 2. Identify the spec source

Use the requirements supplied by the calling implementation workflow. For an integrated feature this is the full parent spec. Otherwise, when the requirements are unknown, look for the originating spec in this order.

1. Issue references in the commit messages (`#123`, `Closes #45`, GitLab `!67`, etc.), fetched via the workflow in the tracker doc.
2. A path the user passed as an argument.
3. A spec file under `docs/`, `specs/`, or `.scratch/` matching the branch name or feature.
4. If nothing is found, ask the user where the spec is. If they say there isn't one, the **Spec** sub-agent will skip and report "no spec available".

### 3. Identify the standards sources

Search the repo for every file that documents how code should be written. When `CODING_STANDARDS.md` or `CONTRIBUTING.md` exists, it must be on the list.

### 4. Dispatch the reviewers

Launch one subagent per brief in parallel. Give each the full change, commit list, review scope (issue or integrated feature), and read-only access to the surrounding source and tests. Each returns its own report under 400 words, with a severity of low, medium or high on every finding. Retry a reviewer that fails or returns an incomplete report once.

| Reviewer | Include in its prompt |
| --- | --- |
| Standards | The [Standards brief](references/standards.md) and the standards sources from step 3 |
| Spec | The [Spec brief](references/spec.md) and the originating requirements |
| Reuse & Simplification | The [Reuse & Simplification brief](references/reuse.md) and the standards sources from step 3, including applicable reuse rules |

Skip only Spec when the user has confirmed there is no spec. A full-spec implementation requires its parent spec.

### 5. Report each outcome

Drop every Reuse & Simplification finding rated low unless its simplification removes more lines than it adds. Give the count of dropped findings and leave their text out.

Present separate reports under `## Standards`, `## Spec`, and `## Reuse & Simplification`. Preserve each reviewer's remaining findings, references and judgement. End with the finding count and worst issue within each axis. Record a confirmed Spec skip explicitly. Report a missing, failed or incomplete required review as incomplete, never as clean.
