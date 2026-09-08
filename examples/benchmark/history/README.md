# Recorded-history comparison — September 8, 2026

This follow-up uses the original explicit-payer trial records: five numerical
cases × two A/B orderings × three repeats × two models. For each source record,
one follow-up shows the model its actual earlier answers and comments; a matched
follow-up omits that history. Both use the same case, explicit payer wording,
questions, and model parameters. This produces 120 interviews and 840 planned
answers, without selecting only earlier failures.

History contains the earlier choice and rationale, calculations, payment
direction, fairness judgment, and explanation, including errors and missing
responses. It does not contain scoring labels or oracle values. Case values were
authored, not elicited from the model; the prompts explicitly preserve that
distinction. The Bob case supplies a group allocation; other cases do not.

Both follow-ups add a self-assessment about fit with stated preferences,
misunderstanding, or changed preferences. The final explanation references the
current choice, fairness judgment, and self-assessment. Self-reported changes
never overwrite the original values, responses, or rent allocation.

## Results

| Model | Without history | With history | Earlier mistakes corrected with history | Earlier correct choices made incorrect |
| --- | ---: | ---: | ---: | ---: |
| gpt-4o-mini | 21/30 | 23/30 | 2 | 0 |
| gpt-4.1-mini | 24/30 | 30/30 | 6 | 0 |

These columns measure personal-choice correctness against the original numerical
preferences. Both arms retained perfect arithmetic and payment-direction scores.
The without-history arms corrected no earlier choice errors. With history,
gpt-4.1-mini corrected all six indifference cases, while gpt-4o-mini corrected two
room-price tradeoffs and still failed all six indifference cases.

An illustrative gpt-4o-mini history response (`tie-ab-payer_explicit-1-with_history`)
acknowledges equal $500 net benefits but again chooses the cheaper room. Its
explanation introduces minimizing expenses as an extra preference. In the same
case, gpt-4.1-mini with history selects Indifferent and explains equal net benefits.
These are examples of explanation behavior, not a systematic free-text score.

One gpt-4o-mini history response claims its preferences changed; this is retained
as a self-report, not accepted as a numerical revision. Some control responses
claim an earlier misunderstanding despite seeing no earlier answers, another
reason not to treat self-assessment as an independent verification.

All 120 records, all 480 objective answers, and all 120 self-assessments were
recovered. Six gpt-4.1-mini control interviews lack valid fairness answers and
dependent explanations. All 60 history interviews are complete. No failed trial
was rerun to improve its score. The history version of gpt-4.1-mini selected
Insufficient information for 23/30 fairness questions, compared with none of its
24 valid control fairness answers; ratings are not scored as correct or incorrect.

Saved Results report **$0.1583762** total model cost versus an estimate of $0.5002.
This is not an independently reconciled invoice and may not include all charges
for failed attempts. See `execution-results.json` for job IDs, source hashes,
provider model versions, and remote-versus-local completion counts.

The original source Results, new Results, plan, survey preview, scored evidence,
and error report are retained in this directory. The original benchmark remains
unchanged. To create another comparison, use `ariel benchmark history SOURCE_PLAN
--results SOURCE_RESULTS... --output NEW_DIRECTORY`, execute the returned external
commands within authorization, and ingest into a new report directory.

This small diagnostic set supports testing history further. It does not establish
general reliability as simulated human subjects. History bundles several kinds
of information and an explicit reminder that past answers may be mistaken, so
the experiment does not isolate which component helps. It also does not implement
confirmation of newly elicited valuations in the rent-study workflow.
