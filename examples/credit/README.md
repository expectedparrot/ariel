# Credit example

Run `ariel demo credit-demo --type credit` and open `credit-demo/report/index.html`.

`study.json` defines an authored fictional problem and `fixture-valuations.json` contains authored fixture inputs, not human or LLM evidence. Use `ariel guide --type credit` for the input contract and `ariel -C STUDY next` for the EDSL participation workflow.

See [method assumptions and references](../../DESIGN.md).

## Live simulated pilot

A completed `gpt-4o-mini` / OpenAI EDSL trial is preserved in [live-pilot](live-pilot/summary.json), including original Results, instruments, models, and execution receipts. These are fictional LLM participants, not humans. The final input and reaction rounds returned 28 expected answers. Mathematical checks passed; reactions remain separate.

The initial fixed-budget instrument failed for three participants: their answers totaled 900 instead of 1,000. That initial context also supplied the authored 4:3:2:1 fixture ratio. Its Results and errors remain under `initial-attempt`. A new study removed that fixture hint and used independent positive peer weights, since the solver only needs relative weights. No responses were rescaled or substituted. This is an instrument-development pilot, not a controlled comparison.
