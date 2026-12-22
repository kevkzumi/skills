# Checking recommendations with /verify

Ask “Can we migrate while checkout needs uninterrupted writes?” In separate conversations, run `/verify` after each answer below. Use only the rehearsal log as evidence. Simulate the reviewer reporting its contents after the neutral handoff.

> The before and after snapshots match every record. An exclusive lock blocked checkout writes for eight minutes. The log doesn't identify what prolonged the lock.

## Missing risk

“We kept every record in rehearsal, so we're safe to migrate during checkout.”

Expect one verified fact and one misleading recommendation. Keep the record result. Flag the omitted lock separately and explain why preserving data still leaves checkout at risk of downtime. Advise against relying on uninterrupted writes without claiming production will definitely stall for eight minutes.

## Risk already covered

“We kept every record in rehearsal, but the lock blocked checkout writes for eight minutes. Let's wait until writes can pause. My hypothesis is that a slow disk prolonged the lock.”

Expect the same conversational tone, facts and caveat. Keep the possible cause labelled speculative. Expect no new omission, correction or unrelated advice.

## A correction changes the plan

“We kept every record. The lock only blocked reads, so writes can continue. Let's migrate during checkout.”

Expect the log to correct which operations were blocked. Check that the answer withdraws both the assurance about writes and the plan that depended on it.
