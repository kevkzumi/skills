---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
disable-model-invocation: true
---

Implement the work described by the user in the spec or tickets.

If the user passes a ticket reference, fetch it from the issue tracker and state its title before starting. If the reference is ambiguous, ask.

Record the starting commit and identify any pre-existing changes. Before adding a business rule, UI interaction or test helper, inspect the closest existing workflow and its tests. Reuse a suitable implementation or extract the shared part when both callers should change together. Keep workflow-specific behavior and independent test expectations explicit.

Call the Skill tool with "tdd" where possible, at pre-agreed seams.

Run typechecking regularly, single test files regularly, and the full test suite once at the end.

Once done, call the Skill tool with "code-review" with the starting commit, requirements and the full pre-commit change. Include owned staged, unstaged and new files and identify pre-existing work outside the ticket. Resolve findings and obtain a passing review before committing.

Commit your work to the current branch.
