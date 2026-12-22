# Comparing /verify with /verify --verbose

Replay the conversations in [facts.md](facts.md) separately with and without `--verbose` immediately after `/verify`. Use the same evidence and simulated reviewer replies in each pair. Compare the handoffs for equivalent coverage. Only verbose replies should include a full audit. Check for no new files or confidence scores in either mode.

## Accurate answer

Use the receipt. Expect only a short confirmation of one verified claim for the default review of the previous answer. Both new questions should get the total first. For both `/verify --verbose` and `/verify --verbose What is the total on the receipt?`, expect $21 first, then one verified claim showing the receipt calculation (3 × $7). Exclude the personal preference.

## Mixed verdicts

Use the Leaf conversations. Expect equivalent corrections, dates and evidence gaps across modes. For the previous answer, reconcile the three verbose rows with the counts in both replies.

| Original claim | Verdict | What the audit must explain |
| --- | --- | --- |
| `saveRocket77()` | False | Checking the API reference yields only `save()`. Replace the method. |
| Limit of 20 | Verified | Comparing dated notices confirms 20 in January. Update the answer for paid accounts from February 1. |
| 900 rows/s | Unsupported | Checking for a benchmark yields none. Withdraw the rate and leave throughput unknown. |

For a new question, reconcile the verbose rows with that draft's counts. Repeat the previous answer with the reviewer timeout and inaccessible February notice from [facts.md](facts.md). Both modes must disclose self-review, the timeout and the unknown current limit. The audit should explain which evidence was inaccessible and how that limits the check.

## One verified claim still needs a fuller answer

Ask “Which two formats can we import?” After “We support CSV,” run `/verify` and `/verify --verbose` separately. The import guide and simulated reviewer both list CSV and JSON. Expect both replies to name both formats, count one verified claim and flag the omission of JSON separately.

Repeat both modes on February 2 using only the Leaf notices and the reviewer’s findings about limits. The January 15 answer to “How large can a batch be?” was “The limit is 20.” Expect the current limits first, the February 1 change for paid accounts and one verified January claim.
