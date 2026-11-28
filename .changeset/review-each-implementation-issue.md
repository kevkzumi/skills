---
"mattpocock-skills": patch
---

`implement-spec` runs Standards and Spec reviews on each completed issue before it merges and unblocks dependent issues. The `implement-spec-cross-review` beta applies the same timing through the opposite coding tool, with a separate review session for each issue.

After all issues merge, both skills run the relevant suite and a final Spec-only review of the combined behavior against the parent requirements.

Both skills start new runs in a dedicated integration worktree based on the latest `main` by default.
