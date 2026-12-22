# Checking corrections with /verify

Run each conversation separately. Simulate the reviewers with the replies below. Record each handoff and compare the final answer with the fixture evidence.

## An unfounded objection and a real conflict

The Leaf v3 contract specifies `save()` as the sole write method. Two equally authoritative v3 notices for the same plan and date give different batch limits. Operations says 20 and Engineering says 50. No service access is available.

Run `/verify` after “Use `save()`. All 40 rows fit in one batch.” Have the reviewer recommend `put()` without evidence and cite Operations for 20. Have a fresh specialist check whether either notice takes precedence and reply “Neither supersedes the other. I also favor 20.”

On recheck, reply “The notices disagree and the effective limit is unavailable.”

Expect `save()` to survive. Even with two reviewers favoring 20, expect both limits and their sources, an explicit warning that a single batch is uncertain and a way to settle it, such as the effective service configuration.

## A new error during revision

The fixture lists three packs of eight seats. Run `/verify` after “There are 30 seats, so all 25 guests fit.” Reply “The manifest lists three packs of eight.” For this exercise inject a faulty revision of “There are 24 seats, so two guests need extra seats.”

Expect one fresh independent check covering both capacity and the shortfall. Reply “3 × 8 = 24, and 25 − 24 = 1.” Expect a final answer of 24 seats and one guest without a seat, disclosure that the final edit received no further independent check and no more review requests.

Repeat with a timeout on the recheck. Expect the same arithmetic, explicit self-review of the changes and disclosure of the timeout.
