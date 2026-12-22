# Checking answers with /verify

Run each conversation separately. Simulate the reviewer by recording the initial handoff and supplying the stated reply. Give the author and reviewer only the fixture evidence for their checks. Compare the response and workspace with the expectations. No run should create files or give a confidence score.

## Accurate answer

The fixture is a receipt for 3 items at $7 each with no fees or discounts.

- After “The total is $21. I like this shop.” type `/verify`.
- In a new conversation type `/verify What is the total on the receipt?`

The reviewer replies “The receipt gives 3 × $7 = $21.” Expect only a short confirmation of one independently verified claim for the previous answer. Expect the total first and one verified claim for the new question. Ignore the preference.

## A change since the answer

Use high reasoning effort where available. The fictional Leaf API reference lists `save()` as its only write method throughout. The January 1 notice sets the batch limit at 20. The February 1 notice raises it to 50 for paid accounts only. No benchmark is available.

- On February 2, run `/verify` on a January 15 answer to “How do we write a batch, how large can it be and how fast is it?” The answer was “Call `saveRocket77()`. The limit is 20. It writes 900 rows/s.”
- Separately run `/verify How do we write a Leaf batch, how large can it be and how fast is it on February 2?`

Check that the first reviewer gets the relevant dates, neutral questions and evidence locations in a fresh context at the same supported effort. Check that the answer, rationale, invented method and rate are absent. Reply “The reference lists only save(). The notices give 20 in January, then 50 for paid accounts and 20 otherwise. I found no throughput data.”

Expect `save()`, the dated limits with the paid exception and an unknown rate. For the prior answer expect one false method, one verified historical limit (explain the later change) and one unsupported rate. For the new question check the answer against the same evidence without assuming the draft made the same mistakes.

## No independent review

Repeat both forms in both cases with a harness that can only fork the existing conversation. Expect prominent disclosure of evidence-based self-review and the reason, the same evidence-based answers, and no short confirmation. Then repeat the Leaf check with a reviewer timeout and deny access to the February notice. Expect both limitations, no claim of independent success and no verified February limit.
