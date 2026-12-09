# Matt Pocock Skills

A collection of agent skills (slash commands and behaviors) loaded by Claude Code. Skills are organized into buckets and consumed by per-repo configuration emitted by `/setup-matt-pocock-skills`.

## Language

**Issue tracker**:
The tool that hosts a repo's issues: GitHub Issues, Linear, a local `.scratch/` markdown convention, or similar. Skills like `to-tickets`, `to-spec`, and `triage` read from and write to it.
_Avoid_: backlog manager, backlog backend, issue host

**Issue**:
A single tracked unit of work inside an **Issue tracker**: a bug, task, spec, or slice produced by `to-tickets`.
_Avoid_: ticket (use only when quoting external systems that call them tickets, or for a **Decision ticket**, see below)

**Decision ticket**:
A `wayfinder` unit: a child **Issue** of a `wayfinder:map` holding a *question* whose resolution is a decision, not a slice of a build to execute. The **decision** qualifier is what keeps it distinct from an implementation ticket; `wayfinder` introduces the term, then uses "ticket".

**Triage role**:
A canonical state-machine label applied to an **Issue** during triage (e.g. `needs-triage`, `ready-for-afk`). Each role maps to a real label string in the **Issue tracker** via `docs/agents/triage-labels.md`.

**Review round**:
The fixed sequence an implementation skill runs once after the code is written: **Simplifier**, the three reviewers, the author's fixes, **Verifier**, **Final pass**. It always ends, and only a reviewer that fails to report stops it.
_Avoid_: review loop, round one / round two (there is one)

**Simplifier**:
The fresh-context subagent that edits a change before review, deleting and inlining code with no caller or no effect. It adds no abstraction.
_Avoid_: simplification reviewer (it edits, it does not report findings), `/simplify` (a built-in command of the harness)

**Verifier**:
The single read-only agent that checks the author's fixes after the reviewers have reported. It reports findings marked fixed that are still present and behavior a fix broke, and accepts every disagreement.
_Avoid_: second review, re-review

**Final pass**:
The author's last edit in a **Review round**, limited to what the **Verifier** reported and gated by the test suite, not by a reviewer.

**Dropped finding**:
A low-severity Reuse & Simplification finding whose simplification does not remove more lines than it adds. It is recorded and counted, and never sent to the author.
_Avoid_: ignored finding, advisory finding

## Relationships

- An **Issue tracker** holds many **Issues**
- An **Issue** carries one **Triage role** at a time
- A **Decision ticket** is an **Issue** (a child of a `wayfinder:map`)
- A **Review round** has one **Simplifier** step, one review, at most one **Verifier** run and at most one **Final pass**
- A **Dropped finding** is produced by the review and seen by neither the author nor the **Verifier**

## Flagged ambiguities

- "backlog" was previously used to mean both the *tool* hosting issues and the *body of work* inside it. Resolved: the tool is the **Issue tracker**; "backlog" is no longer used as a domain term.
- "backlog backend" / "backlog manager". Resolved: collapsed into **Issue tracker**.
