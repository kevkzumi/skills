---
name: verify
description: Check the last answer against evidence or ask a new question and get a checked answer in chat.
disable-model-invocation: true
---

# Verify

- `/verify` checks the preceding assistant answer. If there's none, ask for the answer or question.
- `/verify <question>` starts with a private draft answer to the question.

List each distinct claim that could change the answer, risk assessment or decision. Include numbers, assumptions, causes, recommendations and their conclusions. Skip filler and personal preferences.

## Get independent findings

Start one read-only reviewer in a **fresh context window** with no inherited conversation. Inherit the original reasoning effort when known and supported. Even at high effort, run the same checks.

Give the reviewer only the user's question, relevant constraints, accessible evidence locations and neutral questions covering every material claim. Rephrase any leading premise. For example, ask “Which methods write a batch in this version?” Keep the draft or previous answer, conclusions, proposed verdicts and reasoning out of the handoff until the reviewer returns independent findings.

Ask for sources or observed results, relevant exceptions, counterexamples and gaps. Match the evidence to the claim. Use official documentation for APIs, source code for implementation details, independent calculations for numbers, original studies for scientific claims and dated authoritative sources for changing facts.

If a fresh reviewer is unavailable (including a harness that can only fork this conversation), fails or leaves gaps, do the same evidence checks yourself for the affected claims. Prominently label that work **Self-review** and say why. Identify each check that could not run and the reason. Never treat a failed or incomplete check as a pass.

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

When a premise changes, revisit every conclusion and recommendation that depends on it. Change only what the evidence warrants. Preserve the original tone, supported facts and useful labelled speculation.

## Reply in chat

Give the checked answer first and make clear which review was independent. Follow with concise counts by verdict for the original material claims, material corrections and their evidence, omissions, remaining uncertainties and review limitations. Skip confidence scores. Keep results in chat unless the user requests an artifact.

Always answer a new question. For a previous answer, give only a short confirmation with the verified count if an independent reviewer verified every material claim and there are no material omissions or review limitations.
