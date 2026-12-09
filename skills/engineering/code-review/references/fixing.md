# Fixing findings

Answer every finding: `fixed`, or `disagree` with the reason it is wrong, out of scope, or not worth the change. A disagreement stands. The verifier accepts it and the final report lists it for the user.

Fix small:

- Make the smallest change that resolves the finding.
- Prefer deleting code or calling what already exists.
- Stay within the existing functions, types and modules.
- Add at most one regression test for each behavioral fix.
- Change only what the finding names.
