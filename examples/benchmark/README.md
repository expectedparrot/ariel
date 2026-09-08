# Rent-choice benchmark v1

This benchmark follows the original rent pilot and the reaction rephrasing
experiment. Some subjects treated paying less as personally disadvantageous.
The benchmark tests numerical consistency without treating agreement with the
allocation as the desired answer.

## Design

Five authored cases supply room values and rents explicitly:

| Case | Original A: value − rent | Original B: value − rent | Preferred bundle |
| --- | ---: | ---: | --- |
| Same room, lower rent | 1200 − 700 = 500 | 1200 − 1000 = 200 | A |
| Room-price tradeoff | 1500 − 1300 = 200 | 1100 − 600 = 500 | B |
| Both net benefits negative | 600 − 900 = −300 | 700 − 800 = −100 | B |
| Indifference | 1200 − 700 = 500 | 1400 − 900 = 500 | Indifferent |
| Bob numerical regression | 1200 − 700 = 500 | 900 − 700 = 200 | A |

Every case also appears with A and B reversed. Each ordering is presented with
concise wording and with additional payer-direction explanation. Both variants
state value minus rent, hold the comparison's outside option fixed (none), and
use the same response options and question order. Each cell is repeated three
times per model by default; distinct visible trial identifiers reduce accidental
cache reuse. They do not guarantee independent samples.

The Bob case includes the original proposed group payments: Bob 700, Alice 700,
Claire 1600, with Bob's values 1200, 900, 900 respectively. It omits the earlier
persona and is consequently a numerical regression test, not an exact replication.
Other cases provide no current group proposal; respondents can explicitly say
there is insufficient information to judge group fairness.

## Outcomes decided before execution

Primary: personal bundle choice matches the supplied value-minus-rent preference.
Secondary: each net-benefit calculation, payment direction, all four checks
correct, and consistency after reversing A/B labels. Numerical tolerance is
1e-6 dollars. `Unsure` is retained and counted as incorrect for objective items.

Fairness ratings and explanations are retained without automated correctness
scores. An unfavorable fairness judgment can coexist with a correct personal
choice. Free-text contradictions need review; the numerical checker does not
claim to detect them. Arithmetic questions do not supply answers to the choice
question. Only the final explanation is piped the actual choice and fairness
judgment.

Counts are descriptive. Cases were deliberately chosen to expose specific
mistakes; repeated responses are not independent human subjects. Do not pool
fixture Results with LLM evidence or claim statistical significance from this
small case set. Preserve failed cases, original Results, prompt versions, model
parameters, and cost receipts rather than rerunning until every choice is correct.

## Execute

```bash
ariel benchmark build --models gpt-4o-mini gpt-4.1-mini \
  --repeats 3 --output work/benchmark
ariel benchmark next work/benchmark/plan.json
```

Follow the returned external cost and execution commands within the user's
spending authorization, then the returned ingestion command. The initial
comparison has 120 interviews and 720 answers. Building makes no network calls.
The resulting HTML report links to numerical evidence and references preserved
native Results. Use a new output directory for each plan or report.

The first live run is preserved in [live/README.md](live/README.md), including
response-format failures. It shows why correct arithmetic alone is insufficient:
both models calculated every net benefit correctly but failed the indifference
cases and sometimes chose the wrong room-price tradeoff.

## Next elicitation experiment

Use the benchmark failures to decide whether further wording changes are needed.
Then test valuation confirmation before freezing a preference round: display
the subject's submitted values and a small set of implied room-price tradeoffs;
ask whether those choices match their intended preferences; allow confirmation
or a revised complete valuation vector. Preserve the first answers, confirmation
instrument, and revisions as separate evidence. Do not automatically adjust values
or interpret a fairness objection as a request to change them. This confirmation
stage is a proposed follow-up and is not implemented by benchmark v1.
