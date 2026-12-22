## What it does

Three independent [subagents](https://www.aihero.dev/ai-coding-dictionary/subagent) review the change from a fixed point you name through your working tree by default. Standards checks the repository's engineering rules. Spec checks the originating issue or [spec](https://www.aihero.dev/ai-coding-dictionary/spec). Reuse & Simplification searches surrounding source and tests for behavior the change implements a second time.

A processing table can meet its spec and follow the style guide while duplicating the weighing table's keyboard handling. The reuse reviewer can open the unchanged weighing table and identify the handler both tables could use. You see each reviewer's findings and most serious issue separately.

## When to reach for it

Type `/code-review`, or the agent reaches for it automatically when you ask to review a branch, a PR, work in progress, or anything "since X".

| Your situation | Reach for |
| --- | --- |
| A diff exists and you want to know if it is built right *and* is the right thing | `code-review` |
| You want bugs hunted in the diff: null paths, races, off-by-one | Claude Code's own built-in review, not this one (see the name clash below) |
| Nothing is written yet and you want it written test-first | [tdd](https://aihero.dev/skills-tdd) |
| A spec with several tickets needs building and review | [implement-spec](https://aihero.dev/skills-implement-spec) |
| The whole codebase has drifted, not one diff | [improve-codebase-architecture](https://aihero.dev/skills-improve-codebase-architecture) |
| Something is broken and you do not know why | [diagnosing-bugs](https://aihero.dev/skills-diagnosing-bugs) |

Choose the commit, branch or tag to compare against. The skill checks that it resolves and that the selected change contains work to review before starting the reviewers.

| Scope | Example | What the reviewers see |
| --- | --- | --- |
| Default | `/code-review main` | Changes since the merge base, including commits, staged and unstaged edits and non-ignored new files |
| Committed only | `/code-review main --committed-only` | The change through the current commit, with source read at that commit |
| Exclude unrelated work | `/code-review main Exclude my unrelated edits in billing/` | The default scope with the specified edits excluded |

You can also name exclusions in committed-only mode. When ownership is unclear the reviewer asks before proceeding. Your files stay in place.

## Prerequisites

The Standards axis needs nothing. It reads whatever the repo documents (`CODING_STANDARDS.md`, `CONTRIBUTING.md`, and the like) and falls back on a built-in baseline when the repo documents nothing.

The Spec axis needs a spec to exist and be findable. It looks in this order:

1. Issue references in the commit messages (`#123`, `Closes #45`, a GitLab `!67`), fetched through the tracker doc.
2. A path you pass in as an argument.
3. A spec file under `docs/`, `specs/`, or `.scratch/` matching the branch or feature name.
4. Asking you.

Step 1 depends on the tracker doc, which [setup-matt-pocock-skills](https://aihero.dev/skills-setup-matt-pocock-skills) writes. Without it the axis still works if you hand it a path. With no spec at all, the skill skips the Spec sub-agent and the report says "no spec available" rather than inventing requirements.

## What each reviewer reports

| Reviewer | Evidence you can check |
| --- | --- |
| Standards | The documented rule and affected hunk, or a named code smell and the change it suggests |
| Spec | The relevant spec text and the missing, partial, incorrect or unrequested behavior |
| Reuse & Simplification | The affected locations, the responsibility they share, and the smallest practical simplification |

Reviewers give every actionable finding a severity of low, medium or high, a location, evidence and a recommended fix. Reports scale with the findings without a word limit. The coordinator then filters the reuse report. A low reuse finding is listed only when its simplification removes more lines than it adds. The others are counted in the report and left out, because acting on them grows the change for little gain.

The repository's standards take precedence over the Fowler smell baseline. Reuse rules and simplifications belong to the reuse reviewer. Spec can also verify a requirement that explicitly calls for a shared implementation. Separate workflow rules, independent test expectations and fixtures for older formats are valid reasons to keep code separate.

## Common questions

**It collides with Claude Code's own `/code-review`. What do I do?**

Claude Code includes a bundled skill with the same name. Check [how Claude Code resolves matching names](https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name).

- **Plugin.** Type `/mattpocock-skills:code-review` to select the plugin explicitly.
- **Personal or project skill.** Check `/skills` for the local copy. In a local terminal it takes precedence over the bundled skill for this name.
- **Optional fallback.** Set [`"disableBundledSkills": true`](https://code.claude.com/docs/en/settings-reference#disablebundledskills) in `~/.claude/settings.json` only if you want to turn off bundled skills and workflows across projects.

**Its sub-agents keep invoking `/code-review` again and spawn more agents.**

Several users have reported nested reviews, including one run with more than 50 agents. The expected run starts one subagent per active brief. If reviewers keep spawning more reviewers, check the delegation controls in your harness.

**Should I run it in the same [session](https://www.aihero.dev/ai-coding-dictionary/session) that wrote the code?**

Each reviewer starts in a fresh [context window](https://www.aihero.dev/ai-coding-dictionary/context-window), even when [implement](https://aihero.dev/skills-implement) calls the skill in the authoring session. For an additional independent check, start a new session and supply the same fixed point.

**After every ticket, or once at the end?**

Both work, and the skill does not decide for you. Per-ticket keeps each diff small enough that the Spec axis has one clear spec to check against, which is the mode `implement` uses. Batching to the end of a branch catches interactions between tickets that the per-ticket passes each miss. If you are unsure, review per ticket and run one final pass against the branch point.

**Can I trust the findings?**

Not without checking. Sub-agent output is a hypothesis, not evidence. One team reported a dozen breaking changes that prose-based reviews had missed. The skill presents the three reports as they are, or lightly cleaned. It does not re-verify each claim against the files, so a finding can cite the wrong location or overstate an impact. Read the citation on each finding before you act on it. The skill requires every finding to carry a citation (a standards rule, a smell plus its hunk, a spec line, or shared behavior at specific locations), and that is what makes the findings checkable.

**Why does it find new problems every single time I run it?**

Each fix adds new code to review, and the judgement-call half of the Standards axis gives different results from run to run. One reader described the loop: "/code-review and /improve-code-architecture always find new stuff every time. I implement fixes, rerun these skills, and again and again." There is no convergence guarantee. Treat a pass as a list of leads. Act on the ones with a cited rule behind them, then stop. Do not run it in a loop until it comes back clean, because it never will. [implement](https://aihero.dev/skills-implement) and [implement-spec](https://aihero.dev/skills-implement-spec) run it exactly once for this reason, and hand the fixes to a narrow verifier instead of a second review.

**Which changes does an automated review cover?**

The implementer records the starting commit and identifies unrelated local work before editing. All reviewers get the same scoped change, including intermediate commits and any simplifier commit. For [implement-spec](https://aihero.dev/skills-implement-spec), each ticket uses its pinned integration commit. The final review uses the run's starting commit and checks the entire spec, even if the net change is empty.

## It's working if

- It refuses to start on a bad ref or an empty standalone branch diff, before any sub-agent is spawned.
- The report arrives under separate Standards, Spec, and Reuse & Simplification headings.
- Every Standards finding names either a rule in one of your repo's files or a baseline smell with the hunk quoted. Every Spec finding quotes the relevant spec text.
- Each reuse finding points to the locations you would change together and explains the proposed simplification.
- Low reuse findings that would add code appear as a count, not as findings.
- The closing summary gives a worst issue per axis and declines to pick an overall winner.
- With no spec available, the Spec block says so instead of listing requirements it inferred from the code.

## Where it fits

`code-review` is the review step near the tail of the build chain: `grill-with-docs → to-spec → to-tickets → implement → code-review → retro`. It also stands alone on any branch or PR you point it at.

- [implement](https://aihero.dev/skills-implement) is the closest neighbour. It drives the build and calls this skill once, between its simplifier and its verifier. [implement-spec](https://aihero.dev/skills-implement-spec) calls it once on each completed ticket and once on the integrated feature before delivery.
- [retro](https://aihero.dev/skills-retro) comes after it and tunes it. When a session shows the review missing a class of mistake, `retro` proposes the check or the `CODING_STANDARDS.md` rule the Standards axis then reads.
- [pr](https://aihero.dev/skills-pr) writes the pull request body once the reviewed work goes up.
- [to-spec](https://aihero.dev/skills-to-spec) and [to-tickets](https://aihero.dev/skills-to-tickets) produce the document the Spec axis checks against, so a vague spec makes that axis vague.
- [improve-codebase-architecture](https://aihero.dev/skills-improve-codebase-architecture) is the whole-codebase counterpart, because this review starts from a specific change.

[ask-matt](https://aihero.dev/skills-ask-matt) routes across the whole set when you are unsure which skill the situation wants.
