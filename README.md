# Ariel — fair division with human and simulated participants

[MIT licensed](LICENSE) · [GitHub](https://github.com/expectedparrot/ariel)

![Ariel artwork: two green parrots dividing a seed cake inside expectation brackets.](assets/ariel.png)

Ariel is an agent-first Python package and CLI for turning an allocation problem
into an auditable result. It supports **rent, indivisible goods, bivalued chores,
project credit, and shared fares**, including EDSL instruments for human
participants, LLM-simulated subjects, and mixed studies.

Planning a study with Ariel? Read the [workflow guide](GUIDE.md) before drafting the plan. It is available before installation.

```text
describe → formulate → elicit → validate → freeze → allocate → verify → explain
```

The calling agent helps define the study. EDSL collects preferences and reactions.
A local mathematical engine computes and checks the allocation. Source labels distinguish
human responses, LLM responses, and authored fixtures throughout the workflow.

## Install and try the offline example

Requires Python 3.11 or newer:

```bash
python -m pip install -e .
ariel demo rent-demo
```

Open `rent-demo/report/index.html`. The demonstration uses three fictional
roommates and explicit authored valuations; it makes **zero model calls**.
Its report includes assignments, prices, the full matrix of utility comparisons,
rounding checks, assumptions, and downloadable numerical evidence.

The worked offline allocation is:

| Participant | Room | Rounded monthly payment |
| --- | --- | ---: |
| Alice | Garden room | $1,016.67 |
| Bob | Large street room | $1,066.67 |
| Claire | Quiet interior room | $916.66 |

The unrounded solution gives all three participants utility $383.333333… under
their submitted valuations. The rounded payments also happen to be envy-free in
this example; Ariel checks this separately for every allocation.

An actual 15-answer EDSL pilot, including its six original Results packages,
is saved in [examples/rent](examples/rent/README.md). Its allocation differs from
the authored fixture because the model supplied different preferences.

You can use `python -m ariel` in place of `ariel` from this checkout.

## The other four applications

Each application has an offline worked example and the same define, field,
ingest, freeze, solve, verify, react, and report workflow:

```bash
ariel demo goods-demo --type goods
ariel demo chores-demo --type chores
ariel demo credit-demo --type credit
ariel demo fare-demo --type fare
ariel guide --type goods
ariel example goods-inputs --type goods
```

| Application | Method and checks | Current limits |
| --- | --- | --- |
| Goods | Exact maximum Nash welfare; envy-free up to one item (EF1) and Pareto efficiency checked by enumeration | Additive nonnegative integer values; at most 100,000 possible assignments |
| Chores | Exact search for an EF1, Pareto-efficient allocation | Additive costs of 1 or a common integer `difficult_cost`; at most 10,000 assignments |
| Credit | Impartial division using others' positive relative assessments; exact rational accounting | 3–12 contributors; three-person disagreements may leave credit unassigned, without renormalization |
| Fare | Exact Shapley shares; independent permutation verification, budget balance, solo-fare and coalition checks | 2–7 passengers; complete supplied monotone coalition-cost table; no map or fare lookup |

EF1 means any envy disappears after removing at most one relevant item: an item
from the envied bundle for goods, or from one's own bundle for chores. Pareto
efficiency means no alternative assignment can help someone without hurting
someone else under the submitted additive values or costs. These checks do not
establish that people will like the outcome.

Goods EDSL instruments elicit a 1,000-point budget. Credit asks for independent
positive integer peer weights on a common scale, without self-assessments or a
fixed-sum requirement. Chores elicits
easy/difficult judgments. Fare asks passengers to confirm the supplied cost
table; a requested correction stops ingestion and requires a new specification.
The fare table remains externally supplied evidence even when an LLM confirms it.

Reactions include each participant's own submitted inputs, the public outcome,
and their own recorded reaction history. They remain separate from inputs used
by the solver. All four applications support native EDSL packages and preserve
original Results with human, LLM, or fixture source labels.

The chores implementation is a small-instance exact search, not the cited
paper's scalable algorithm. Shapley shares need not satisfy solo-fare bounds or
coalition stability for every admissible table; reports show these checks
separately, including any effects of cent rounding. Method assumptions and
primary references are in [DESIGN.md](DESIGN.md).

## Start with the agent guidance

```bash
ariel guide
ariel -C my-study next
ariel capabilities
```

`ariel -C my-study next` guides the calling agent through setup and execution.
Before initialization it lists the missing decisions: problem type, participants,
problem inputs, and participation mode. Use `ariel guide --type TYPE` for the
corresponding specification and example inputs. After each action, call `next`
again for the current phase, missing information, and next command. The calling
agent turns this JSON guidance into a conversation with the user; the CLI itself
does not run an interactive question-and-answer wizard.

Every operational command emits one JSON envelope:

```json
{
  "schema_version": 1,
  "command": "next",
  "status": "ok",
  "argv": ["next"],
  "data": {},
  "artifacts": [],
  "warnings": [],
  "errors": [],
  "next_steps": []
}
```

`next` inspects saved state and returns the appropriate command. Errors use the
same envelope and a nonzero exit status. `--help` provides conventional CLI help.

For a rent study, the agent should establish the rooms, participants, total
rent, price policy, and participation mode. Each simulated participant needs a
persona; every room needs a useful description for elicitation. `ariel guide --type rent`
includes an editable specification and valuation format.

## Run simulated subjects through EDSL

```bash
python -m pip install -e '.[fielding]'
ep check
ariel example simulated-rent
ariel -C simulated-rent field build \
  --model gpt-4o-mini --output simulated-rent/field-preferences
ariel -C simulated-rent next
```

`example` creates a study and example input files but imports no preferences.
The field builder writes a personalized Survey, AgentList, Jobs package,
JSON survey preview, and Humanize schema for each participant. All `.ep`
artifacts use native EDSL persistence. The returned manifest records the model,
instrument definitions, identities, conversion scale, hashes, and expected
response counts.

The three-person preference round has six answers: room valuations and a
rationale from each subject. The valuation question allocates exactly 10,000
points across the rooms; Ariel converts those points into currency using the
recorded total rent. The follow-up rationale references the subject's actual
point allocation.

Inspect the plan and run the **exact external `ep run` commands returned by
`next`**, within the user's authorization. Ariel itself never executes models.
For example, one participant's command has this form:

```bash
ep run --jobs simulated-rent/field-preferences/alice/jobs.ep \
  --output simulated-rent/field-preferences/alice/results.ep
```

Once all three Results packages are available, use the returned field record ID:

```bash
ariel -C simulated-rent field ingest FIELD_RECORD_ID --results \
  simulated-rent/field-preferences/alice/results.ep \
  simulated-rent/field-preferences/bob/results.ep \
  simulated-rent/field-preferences/claire/results.ep
ariel -C simulated-rent preferences freeze
ariel -C simulated-rent solve
ariel -C simulated-rent verify
ariel -C simulated-rent report --output simulated-rent/report
```

Ingestion requires the complete round. Missing, duplicate, malformed, incorrectly
attributed, or changed-instrument responses fail before registration. The package
retains copies of the original Results and records their hashes and model
metadata. Test-model answers without human collection evidence are labeled `fixture`.

### Collect reactions to the allocation

```bash
ariel -C simulated-rent field build --stage reactions \
  --model gpt-4o-mini --output simulated-rent/field-reactions
ariel -C simulated-rent next
```

Each subject sees the proposed rooms and rounded payments plus their own prior
valuations. Reaction instrument v2 explicitly explains that the tenant pays rent
and that net benefit equals room value minus rent. Two comprehension questions
check payment direction and the subject's net-benefit calculation. Incorrect
answers remain in the data and are flagged in the report; they are not filtered
out or corrected before the subject evaluates the proposal.

The survey then asks for perceived fairness on a 1–7 scale, acceptance, and an
explanation linked to the actual rating and decision. Acceptance means agreeing
to the proposed room and rent; rejection means asking to continue the discussion,
without a guaranteed alternative offer. The three-person round has 15 answers.
These subjective responses remain separate from the numerical fairness checks.
After external execution, ingest them with the returned command and create a
new report directory containing the reactions.

The original live pilot used the earlier three-question reaction instrument.
Existing manifests and Results keep their original wording. New field rounds
record `instrument_version` explicitly and preserve earlier reaction rounds.

Newly built reactions now use **v3**, which adds each participant's own original
valuation rationale and all prior reactions to the current allocation. Prior
answers, comments, source labels, and model metadata are retained verbatim;
incorrect earlier calculations are not silently corrected. Other participants'
response histories are not included. Source evidence is checked before building
and ingesting the follow-up.

A sixth question asks whether the participant's recorded values still fit,
whether they misunderstood something earlier, or whether they want a new
valuation round. The final explanation sees this answer. A revision request
appears in the report and in `next` guidance, but does not change the frozen
values or allocation. Only a separate complete preference submission can do that.
The three-person v3 reaction round contains 18 answers. Supply `--service openai`
alongside an OpenAI model name when building to avoid model-service discovery.

Every reaction round names its allocation. Importing new preferences makes old
snapshots and runs stale and prevents old reaction instruments from being attached
to a new allocation. Use a new study for independent replications, changed
personas, or alternative study definitions.

## Controlled simulated-subject benchmark

The rent-choice benchmark tests whether subjects follow explicit numerical
preferences before using them to evaluate allocation mechanisms:

```bash
ariel benchmark build --models gpt-4o-mini gpt-4.1-mini \
  --repeats 3 --output rent-benchmark
ariel benchmark next rent-benchmark/plan.json
```

This builds **120 interviews / 720 answers** offline: five authored cases,
two A/B orderings, two prompt variants, three repetitions, and two models.
The cases cover lower rent for the same room, room-price tradeoffs, negative
net benefits, indifference, and the earlier Bob allocation as a numerical
regression case. Models use temperature 0.5 and a 256-token output limit.

Both prompt variants state the same utility assumptions. The explicit variant
adds an explanation of payment direction; response options and question order
stay fixed. Trial identifiers appear in the prompts and execution uses `--fresh`
to reduce cache reuse. Choice is not piped from prior arithmetic answers.
Group fairness and the subject's explanation are collected separately and
are never scored as right or wrong.

`benchmark next` returns cost-estimation, external execution, and ingestion
commands. Review the estimates against the user's authorized spending limit;
an estimate is not an enforced billing cap. After executing the external jobs,
run the returned `benchmark ingest` command. It validates the complete model
and trial grid, instrument, participant, scenarios, and model parameters before
writing a new HTML report with JSON evidence and copies of original Results.
Existing field packages and reports cannot be overwritten.

If a remote run returns trial records with missing answers, retrieve its Results
with `ep jobs results JOB_UUID --output partial.ep`. The explicit ingestion option
`--allow-partial-answers` preserves those missing answers and reports their counts.
It still requires every planned trial and the same provenance checks. Missing
objective answers count as not correct in the full trial denominator; missing
fairness answers are not converted into ratings. Preserve the remote error report
alongside the Results. Do not rerun failed trials merely to improve the scores.

The report gives correctness counts by model and prompt, consistency under
A/B reversal, individual failures, and every subjective explanation. Results
from `--models test` remain labeled fixtures. These are diagnostic cases, not
human evidence or estimates of model performance on a representative population.
See [the benchmark protocol](examples/benchmark/README.md) for interpretation
and the next elicitation experiment.

### Compare reactions with and without prior answers

```bash
ariel benchmark history rent-benchmark/plan.json \
  --results rent-benchmark/model-1-results.ep rent-benchmark/model-2-results.ep \
  --output history-comparison
ariel benchmark next history-comparison/plan.json
```

This creates matched follow-ups for every explicit-payer trial, including earlier
mistakes. Both arms use the same case, question wording, and model parameters.
The history arm additionally sees that model's actual previous choice, arithmetic,
payment direction, fairness answer, explanation, and answer comments. Missing
answers remain missing. It does not see correctness labels or computed answer keys.
The control arm answers the same case without those earlier responses.

Each arm adds a self-assessment about whether the current choice fits the stated
preferences or reflects a misunderstanding or preference change. Such reports
do not edit the original numerical values or any rent allocation. The report
counts corrections, regressions, and persistent errors separately. All original
Results and source identities are retained. This is a comparison using the
benchmark's authored numerical values, not a claim that those values were elicited
from the model. Execute externally and ingest as for the original benchmark;
use `--allow-partial-answers` if the retrieved records contain missing answers.

## Human and mixed participation

Set each participant's `kind` to `human` or `simulated` in the study specification.
A mixed study uses the same valuation scale and allocation engine for everyone.
The field builder emits model-run commands only for simulated participants.
For humans, it supplies a personalized survey, identity-bearing AgentList,
preview, Humanize schema, and explicit `ep humanize` creation/retrieval commands.

Humanize hosting, invitation delivery, and response retrieval are external EDSL
operations. Preserve the supplied `ariel_participant_id`, `ariel_field_id`, and
`ariel_kind` traits when collecting Results. Save the JSON stdout from
`ep humanize responses` as a receipt and pass it to ingestion with
`--human-receipts receipt.json` (one receipt per human Results package).
Ariel matches the native Results commit, response count, respondent and response
UUIDs, and the expected instrument. It preserves that receipt with the Results.

This matters because EDSL reconstructs Humanize answers using a test-model
transport. A test-model record alone is a fixture, not evidence of human
participation. Human source attribution requires the separate Humanize receipt;
it relies on the supplied collection evidence, not independent server
authentication by Ariel. Live Humanize hosting has not been exercised by the
simulated-roommate pilot.

An organizer can also import a
complete set of explicit human valuations without hosted collection:

```bash
ariel -C human-study init --spec study.json
ariel -C human-study preferences import valuations.json --source human
```

Human imports require all participants to be declared human. Mixed studies use
the fielding path. Direct imports of fictional values must use `--source fixture`.

The HTML report is an **organizer report**: its evidence download includes all
submitted valuations. Review it before sharing with participants.

## Mathematical contract

The implementation follows Gal, Mash, Procaccia, and Zick,
[*Which Is the Fairest (Rent Division) of Them All?*](https://procaccia.info/wp-content/uploads/2017/11/rent.pdf):

1. Find a room assignment maximizing the sum of assigned room values.
2. Holding that assignment fixed, solve a linear program maximizing the lowest
   participant utility, subject to envy-freeness and prices summing to the rent.
3. Independently recompute the bijection, rent balance, price-policy compliance,
   and every pairwise envy inequality.

Utilities are quasi-linear: `value(participant, room) - price(room)`. Each
participant's nonnegative valuations must sum to total rent. A study has 2–50
participants and exactly one room per participant. Missing preferences never
become zero valuations.

The default `price_policy: nonnegative` disallows subsidies and can be infeasible.
`price_policy: unrestricted` explicitly allows negative room prices. Ariel never
silently relaxes the selected policy. Hard affordability budgets, room exclusions,
couples, shared rooms, and other side constraints are not implemented; unknown
specification fields are rejected.

Verification uses an absolute tolerance of `1e-6` currency units. Solver status
and SciPy version accompany each result. Maximin optimality is **solver-reported**;
the separate verifier checks feasibility and envy, not an independent proof of
optimality. Under the stated model, envy-freeness implies Pareto efficiency.
Neither property establishes strategy-proofness or subjective satisfaction.

Largest-remainder rounding preserves the rent total in cents. Ariel verifies that
rounded proposal separately and reports any envy introduced by rounding. The
full unrounded prices remain in the evidence JSON.

## Project state and development

`.ariel/` stores the study definition and immutable, content-checked preference,
snapshot, fielding, allocation, reaction, and report records. Original EDSL
Results are retained under `.ariel/evidence/`. Public field packages and reports
go to explicit output directories and cannot overwrite previous outputs.

```bash
python -m pytest -q
python -m compileall -q ariel
python -m build --no-isolation
```

The tests include closed-form two-person optimality comparisons, rounding effects,
invalid-input rejection, state invalidation, report escaping, and native EDSL
preference/reaction round trips. The EDSL integration tests use visibly authored
fixtures and make no network calls.

Worked application inputs are under `examples/goods`, `examples/chores`,
`examples/credit`, and `examples/fare`. These examples are newly authored;
they do not claim to reproduce Spliddit's current deployed examples exactly.
