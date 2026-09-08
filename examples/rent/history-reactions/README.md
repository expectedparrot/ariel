# Roommate reactions with history

This completed EDSL pilot exercises the normal rent-study workflow using reaction
instrument v3 and the same gpt-4o-mini model as the earlier roommate rounds.
Each participant sees their own submitted valuations, valuation rationale, and
two previous reactions to this allocation. The prior answers retain source
labels and model metadata, including mistakes. Other participants' response
histories are not shown.

The new sixth question asks whether the recorded preferences still fit, whether
the participant misunderstood something earlier, or whether they want a separate
valuation round. A revision request cannot alter frozen values or an allocation.

| Participant | Room | Monthly rent | Fairness | Decision | Revision requested |
| --- | --- | ---: | ---: | --- | --- |
| Alice | Garden | $700 | 7/7 | Accept | No |
| Bob | Large street | $700 | 2/7 | Reject | No |
| Claire | Quiet interior | $1600 | 5/7 | Accept | No |

All three correctly answer that they pay rent and calculate a net benefit of
$500. All 18 answers were recovered. Ratings and decisions match the preceding
reaction round. No claim of an acceptance improvement is warranted.

Bob now explicitly recognizes that the lower rent is appealing, but still
objects to street noise and the group split. His noise concern remains in tension
with his supplied persona, which tolerates street noise, and he uses his own
valuation of Claire's room while also acknowledging that her values are unknown.
History therefore does not eliminate all inconsistencies. His objection remains
in the evidence; it is not a numerical allocation failure.

The same allocation passes independent checks of rent balance, assignment,
price policy, and envy-freeness, including cent-rounded payments. Optimality
remains solver-reported. These checks concern frozen submitted values and do not
guarantee agreement with the proposal.

Original Results, execution receipts, survey previews, the field manifest,
ingested reactions, and a concise summary are preserved here. Results report
$0.00629235 total model cost (under one cent). This is recorded model cost, not
an independently reconciled invoice. No responses were rerun to obtain agreement.

New `ariel ... field build --stage reactions` commands include this participant
history automatically. Use `--model gpt-4o-mini --service openai` for the model
used here. Earlier instruments and reports remain unchanged. If a participant
requests revised values, the organizer report and `ariel ... next` identify the
request; a complete new preference round is needed before solving again.
