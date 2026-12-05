---
"mattpocock-skills": patch
---

`implement-spec` runs Standards, Spec, and Reuse & Simplification reviews on each completed issue before it merges and unblocks dependent issues. The `implement-spec-cross-review` beta applies the same timing through the opposite coding tool, with a separate review session for each issue.

After all issues merge, both skills run the relevant suite and all three reviews on the combined result against the parent requirements. The same reviewer briefs apply to standalone code review and single-ticket implementation.

Both skills start new runs in a dedicated integration worktree based on the latest `main` by default.
