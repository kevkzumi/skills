---
name: verify
description: Check the last answer or completion report against evidence, or ask a new question and get a checked answer.
disable-model-invocation: true
---

# Verify

- `/verify` checks the preceding assistant answer or completion report. If there's none, ask for the answer or question.
- `/verify <question>` starts with a private draft answer to the question.
- `/verify --verbose` and `/verify --verbose <question>` run the same checks as their default forms and add a full audit to the reply.

List each distinct claim that could change the answer, risk assessment or decision. Include numbers, assumptions, causes, recommendations and their conclusions. Skip filler and personal preferences.

Preserve existing edits. Neither you nor any reviewer should change the work, repair defects or commit. Pass these limits and the user's execution constraints to every reviewer. Run only safe, authorized checks. Obtain any additional permission needed before running a check. Never repeat a consequential action such as a deployment to prove it happened.

## Get independent findings

Start one read-only reviewer in a **fresh context window** with no inherited conversation. Inherit the original reasoning effort when known and supported. Even at high effort, run the same checks.

Give the reviewer only the user's question, relevant constraints, accessible evidence locations and neutral questions covering every material claim. Rephrase any leading premise. For example, ask “Which methods write a batch in this version?” Keep the draft or previous answer, conclusions, proposed verdicts and reasoning out of the handoff until the reviewer returns independent findings.

Ask for sources or observed results, relevant exceptions, counterexamples and gaps. Match the evidence to the claim. Use official documentation for APIs, source code for implementation details, independent calculations for numbers, original studies for scientific claims and dated authoritative sources for changing facts.

If a fresh reviewer is unavailable (including a harness that can only fork this conversation), fails or leaves gaps, do the same evidence checks yourself for the affected claims. Prominently label that work **Self-review** and say why. Identify each check that could not run and the reason. Never treat a failed or incomplete check as a pass.

## Check completion reports

Compare each reported change with the delivered work. Inspect the relevant source and diffs, including staged, unstaged and untracked work. Check logs and test results against the revision and inputs they covered. If current evidence is missing or stale, reproduce the relevant check when safe and authorized.

Report each check’s outcome, distinguishing prior results from runs during review. Separately describe which behaviors the assertions cover. Call out failures, stale results, skipped checks and missing permissions. A new pass cannot prove an earlier run. For example, passing tests for current clients leave backward compatibility unsupported without evidence about older clients.

## Compare with the original

Inspect what the evidence actually establishes. Agreement alone proves nothing. Distinguish what was true when the answer was given from what changed later. Date the change and give the current answer.

After the factual check, read the full answer. Does each conclusion follow? Test hidden assumptions and causal links against alternative explanations and relevant exceptions.

Flag omissions separately only when they materially change the answer, decision, recommendation or risk assessment. Explain what's missing and why it matters. Skip unrelated improvements.

Assign each original material claim one verdict.

| Verdict | What to do |
| --- | --- |
| Verified | The evidence supports it. Keep it. |
| False | Credible evidence contradicts it. Correct it and cite the evidence. |
| Misleading | Framing, a faulty inference or missing context changes the meaning. Restore the qualification or revise the conclusion. |
| Unsupported | The evidence falls short. Explain the gap and qualify or remove the assertion. |
| Speculative | Keep useful hypotheses or predictions clearly labelled. |

## Resolve disagreements

Check every objection against the underlying evidence. Reject unsupported fixes and preserve accurate content. Neither a vote nor higher reasoning effort settles a claim.

Before revising, add read-only reviewers only when a focused check could clarify conflicting evidence, a consequential open question or a distinct specialist issue. Use the same neutral handoff in a fresh context window for each. Raise reasoning effort where supported and useful for difficult, consequential unresolved questions.

If a disagreement persists, explain what each source supports, how the uncertainty affects the answer and what evidence would settle it.

## Recheck corrections

When a premise changes, update every dependent conclusion and recommendation only as far as the evidence warrants. Preserve the original tone, supported facts and useful labelled speculation.

If you revised the answer, request **one** independent check in a fresh context window. Use the same read-only evidence checks and self-review fallback. Ask the reviewer to check the revised claims and affected conclusions for new errors.

Assess the findings against evidence, make at most one further round of corrections, then stop. Disclose remaining uncertainty, any unavailable review and which final changes received no independent check.

## Reply in chat

Keep results in chat unless the user explicitly requests an artifact. Skip confidence scores.

Always answer a new question. For a previous answer in default mode, give only a short confirmation with the verified count if every material claim was independently verified and there are no material omissions, material changes in the facts since the answer or review limitations.

In all other cases, give the checked answer first, then counts by verdict for the original material claims. Explain material omissions, missing evidence, remaining uncertainty, unresolved disagreements and any limits on independent review. Make clear which checks were independent.

- By default, briefly summarize material corrections and their evidence.
- With `--verbose`, include the full audit even for an accurate previous answer. Show one row per original material claim from the previous answer or private draft. Give the claim, verdict, verification method, evidence source or observed result and any correction. Check that the rows match the counts for each verdict. Never count revisions as additional claims.
