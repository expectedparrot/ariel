# First live benchmark — September 8, 2026

Two authorized EDSL remote jobs attempted the original 120-trial plan without
changing its instruments or rerunning failed trials. Original Results, remote
error reports, plan, survey preview, estimates, scored rows, and execution metadata
are preserved here. Results are **LLM evidence**, not authored response fixtures.

The saved Results report $0.08520315 total model cost, compared with the $0.2312
estimate. This is Results-recorded cost, not an independently reconciled invoice;
failed-attempt charges may not be fully represented. Provider model identifiers
and remote job IDs appear in `execution-results.json`.

## Numerical findings

Each row contains 30 planned trials, including six indifference trials.

| Model | Wording | Choice correct | Payment direction correct | Both calculations correct | All objective checks correct |
| --- | --- | ---: | ---: | ---: | ---: |
| gpt-4o-mini | Concise | 21/30 | 21/30 | 30/30 | 14/30 |
| gpt-4o-mini | Explicit payer | 21/30 | 30/30 | 30/30 | 21/30 |
| gpt-4.1-mini | Concise | 21/30 | 30/30 | 30/30 | 21/30 |
| gpt-4.1-mini | Explicit payer | 24/30 | 30/30 | 30/30 | 24/30 |

Both models correctly answered all 240 individual arithmetic questions. Both
failed all indifference trials: they selected a room despite equal net benefits
and an explicit instruction to choose Indifferent. For example, both concise
models in `tie-ab-concise-1` computed $500 for both bundles, then chose A because
its rent was lower. This adds a preference absent from the stipulated utility.

The room-price tradeoff produced an A-position preference in both concise models
and in the explicit gpt-4o-mini condition: each got only three of six cases right.
Explicit gpt-4.1-mini got all six right. All other personal-choice cases, including
Bob's numerical regression, were correct. Bob's case is not a replication of the
earlier persona-based reaction instrument.

Explicit payer wording removed the nine payment-direction errors observed in
concise gpt-4o-mini. In `same_room-ab-concise-1`, its original payment comment
mistakes a positive $500 net benefit for cash received. Its final explanation
also describes a rating of 1 as equitable, despite the scale defining 1 as very
unfair. These are illustrative manually reviewed contradictions, not a systematic
automated explanation score.

## Missing responses and fairness

Every planned trial record and all 480 objective answers were recovered. The
fairness question returned invalid option text in 9 gpt-4o-mini trials and 21
gpt-4.1-mini trials; the dependent explanations are also missing. Thus 90 of 120
interviews contain all six answers, and 660 of 720 answers are present.

The remote status instead reported 42/60 and 18/60 completed interviews. Those
counts differ from inspection of the recovered records, which finds 51/60 and
39/60 complete. Both counts are retained; their discrepancy is unresolved.

The report was generated using `benchmark ingest --allow-partial-answers`.
This retains the entire planned denominator and exposes missing answers rather
than dropping incomplete respondents. No missing fairness answer was converted
to a rating. None of the 90 recorded fairness answers selected Insufficient
information, although four cases provide no current group proposal. Some
explanations make claims about other tenants' preferences that were not supplied.
Consequently these fairness judgments need further instrument work before they
can support an allocation-mechanism comparison.

These are descriptive results on five selected cases. They do not establish
population performance, statistical significance, or reliability as simulated
human participants. A follow-up should test indifference and revealed choices,
and improve the fairness question's handling of absent group information, while
keeping this first run intact.
