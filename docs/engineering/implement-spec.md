## What it does

`implement-spec` takes a [spec](https://www.aihero.dev/ai-coding-dictionary/spec) and its [tickets](https://www.aihero.dev/ai-coding-dictionary/ticket) and lands the whole thing in one run. The orchestrating [agent](https://www.aihero.dev/ai-coding-dictionary/agent) hands each ticket to an implementer [subagent](https://www.aihero.dev/ai-coding-dictionary/subagent) working in its own git worktree, takes each finished ticket through one review round built around [code-review](https://aihero.dev/skills-code-review), and merges the result into a single **integration branch**.

It reads the tickets as a **task graph**, not a list. Blocking edges decide what can start, so at any moment there is a **frontier** of tickets whose blockers have all landed, and every ticket on the frontier runs at once. That is the difference from working the tickets one by one. The graph's shape sets the pace, not the tickets' order on the tracker.

## When to reach for it

You invoke this by typing `/implement-spec`, and the agent won't reach for it on its own.

| Your situation | Reach for |
| --- | --- |
| A spec, split into tickets with blocking edges, that you want landed in one run | `/implement-spec` |
| One ticket at a time, in your own [context window](https://www.aihero.dev/ai-coding-dictionary/context-window), [clearing](https://www.aihero.dev/ai-coding-dictionary/clearing) between tickets | [implement](https://aihero.dev/skills-implement) |
| A spec that isn't split into tickets yet | [to-tickets](https://aihero.dev/skills-to-tickets) first |
| A small piece of work with no real graph to it | [implement](https://aihero.dev/skills-implement) directly |

## Prerequisites

- **An issue tracker.** The skill reads the tickets from, and resolves them on, the tracker [setup-matt-pocock-skills](https://aihero.dev/skills-setup-matt-pocock-skills) configured. If none has been configured, it stops and tells you to run that first rather than guessing.
- **Tickets with blocking edges**, as [to-tickets](https://aihero.dev/skills-to-tickets) writes them. Without edges the graph is flat and every ticket starts at once.
- **A [harness](https://www.aihero.dev/ai-coding-dictionary/harness) that runs subagents in the background and gives each one a git worktree.** The skill exists to run tickets at the same time, so on a harness that runs subagents one at a time, it is only a slower `implement`.

## The integration branch

A new run creates a dedicated integration worktree from the freshly fetched `main`. In a local-only repo it uses local `main`. You can name another base explicitly. Your current checkout stays available for your own work, even if you started the skill on a feature branch with uncommitted edits. A resumed run uses its existing integration worktree.

The coordinator checks the tickets against the parent spec for gaps and contradictions, tracks dependencies and manages the worktrees. It delegates all hands-on work, including debugging and conflict resolution, to subagents with fresh context windows.

| Stage | What you can expect |
| --- | --- |
| Build | Each ready ticket gets its own worktree and implementer. The implementer checks nearby workflows for reuse, builds with [tdd](https://aihero.dev/skills-tdd) and commits the change. |
| Review one ticket | The merger brings the ticket up to the pinned integration commit and checks it. After simplification, Standards, Spec, and Reuse & Simplification review the change once, including conflict resolutions. |
| Resolve findings | A fresh implementer fixes or explains each finding. A verifier checks the fixes. A final pass addresses only what the verifier reports. Disagreements and outstanding findings stay visible. |
| Integrate | The merger fast-forwards the integration branch. Each merge releases dependent tickets while other implementers keep building. |
| Validate | After the suite passes, [code-review](https://aihero.dev/skills-code-review) runs in committed-only mode as part of the integrated review round. It checks all changes since the starting SHA against the full parent spec. The merger reruns the suite on the final commit. Incomplete reviews and failing tests block delivery. |

The coordinator saves each ticket’s findings, resolutions, review outcomes and verification result (or reason for skipping) outside its worktree. A resumed run can rebuild the report even after cleanup. Dropped findings appear only as a count.

The integrated review can catch problems no single ticket exposes. For example, an endpoint and its UI might each meet their own requirements while disagreeing on how to represent an empty result.

## Delivery

- **With a PR.** If you request one or the tracker closes work through PRs, the first merge opens a draft. After validation, [pr](https://aihero.dev/skills-pr) shapes an updated body with the actual changes, test evidence, limitations and deviations. Human additions and closing references survive. One review comment summarizes each ticket and the combined result, with expandable findings, resolutions, disagreements, outstanding verifier findings, dropped counts and validation evidence. Reruns update that comment in place. The PR stays in draft until the report and body are current and its head matches the tested SHA.
- **Without a PR.** The coordinator resolves the tickets through the configured tracker and reports the integration branch. This also works offline with a local repository and markdown tracker.

The coordinator removes completed ticket worktrees and keeps the integration worktree. The closing report gives its path and branch.

Implementers talk to the orchestrator through [context pointers](https://www.aihero.dev/ai-coding-dictionary/context-pointer) (the spec, the ticket, shared exploration notes, earlier commits) rather than pasted summaries. This keeps each subagent's prompt small and leaves room in the orchestrator's window for the graph.

## Common questions

**How is this different from running `/implement` on each ticket myself?**

This is the question the skill exists to answer. Before it shipped, people kept building their own versions, and one user described the need: they wanted "subagents implement the tickets" instead of having "to individually create new session and tell them to implement a ticket one by one, when a spec may contain over 5 tickets." With `implement` you are the dispatcher: one [session](https://www.aihero.dev/ai-coding-dictionary/session) per ticket, clearing in between, and keeping track yourself of which tickets are unblocked. `implement-spec` hands that job to one orchestrating session. You can follow the three review outcomes as each ticket lands. To start a run, clear the context and type `/implement-spec` with a pointer to the spec (an issue number or a file path). For a small change with no real graph, skip it and use `implement` directly.

**Does it need GitHub? I want it to stop at the branch.**

No, not any more. One user who liked the in-progress version had exactly this complaint: "it creates a PR at the end, which requires an online repository like GitHub. I wish it could do the same work offline and stop at the branch where all the work is merged." The run now ends on the integration branch. A PR opens only when the configured tracker closes work through PRs or you ask for one, so on a local markdown tracker the run ends with every ticket resolved and the work merged on the branch.

**Will the Spec reviewer flag work assigned to a later ticket?**

Each review uses the current ticket's acceptance criteria. The parent spec supplies context. For example, if one ticket adds an endpoint and another adds its UI, the endpoint can pass review before the UI exists. If the UI ticket depends on the endpoint, it can start as soon as the reviewed endpoint lands.

**Does it drive tdd like implement does?**

It does now, though it didn't at first. Users running the in-progress version noticed that "the implementer subagents don't inherit the /tdd directive", so red-green stopped as soon as they scaled up from one ticket to a whole spec. Each implementer now builds its ticket with `tdd`. There is still no step where you agree seams interactively, as there is in an `implement` session, so name the seams in the spec or the tickets if you want them pinned.

**Two implementers running in parallel collided on the same file, or picked different names for the same thing.**

Worktrees don't remove collisions; they postpone them to merge time. A blocking edge written from ticket text is a guess about which files each ticket will touch, and two tickets on "different parts of the codebase" still share a message catalogue, a config registry, or a type. Each implementer sees only its own ticket and the shared notes, never the other's work in progress, so one user's web and mobile tickets added the same string as `blockedSince` and `blockedOn`. When two frontier tickets touch one shared file, either add a blocking edge between them so they run one after the other, or have the exploration notes fix the exact names each ticket adds.

**Blocked tickets never start, even after their blocker has merged.**

This is a known problem on GitHub. The tracker's blocked-by count only drops when a blocker *closes*, and tickets typically close when the PR merges, which is the end of the run. The tracker is the right source for the starting graph but a stale one mid-run. Tell the orchestrator to track which tickets have merged into the integration branch itself and compute the frontier from that.

**Does this replace Sandcastle or an AFK script?**

No. People ask because the skills now reach into implementation: "is Sandcastle still relevant? Your skills now seem to be able to handle implementation as well." `implement-spec` puts an agent in charge of orchestration inside one harness session, which needs no infrastructure and lets you watch and steer. For work that is truly [AFK](https://www.aihero.dev/ai-coding-dictionary/afk), a deterministic loop ([Sandcastle](https://github.com/mattpocock/sandcastle), a shell script, a CI job) is faster, cheaper, and more reliable, because no agent makes the orchestration decisions.

**A ticket's key test was skipped inside its worktree, and it reported green.**

A worktree holds only what git tracks. Tests that read gitignored fixtures, local databases, or credentials can silently skip there. If a ticket depends on those fixtures, make them available to the test in the ticket or integration worktree so it exercises the implementation under review.

## It's working if

- Several implementers are running at once whenever the graph allows, not one after another.
- A ticket starts as soon as its last blocker lands on the integration branch, not when the whole run ends.
- Every ticket's trace shows `tdd` running, with a failing test before the code.
- Each ticket has separate Standards, Spec, and Reuse & Simplification outcomes, a simplifier outcome and line counts before it lands, and its reviewers ran once.
- Before delivery, you see the three integrated review outcomes, reviewed SHA and final tested SHA.
- If there is a PR, you see one consolidated review comment and an updated description.
- The run reports the path and branch of the integration worktree so you can inspect the result.

## Where it fits

`implement-spec` is the build step of the main chain, as the parallel alternative to running [implement](https://aihero.dev/skills-implement) once per ticket:

```txt
grill-with-docs → to-spec → to-tickets → implement-spec → retro
```

Its neighbours are [to-tickets](https://aihero.dev/skills-to-tickets), which declares the blocking edges it reads as a task graph, and [code-review](https://aihero.dev/skills-code-review), which it runs on each ticket before merging it. [ask-matt](https://aihero.dev/skills-ask-matt) is the router over the whole set when you are not sure which flow you are in.
