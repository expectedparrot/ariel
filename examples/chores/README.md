# Chores example

Run `ariel demo chores-demo --type chores` and open `chores-demo/report/index.html`.

`study.json` defines an authored fictional problem and `fixture-valuations.json` contains authored fixture inputs, not human or LLM evidence. Use `ariel guide --type chores` for the input contract and `ariel -C STUDY next` for the EDSL participation workflow.

See [method assumptions and references](../../DESIGN.md).

## Live simulated pilot

A completed `gpt-4o-mini` / OpenAI EDSL trial is preserved in [live-pilot](live-pilot/summary.json), including original Results, instruments, models, and execution receipts. These are fictional LLM participants, not humans. The final input and reaction rounds returned 27 expected answers. Mathematical checks passed; reactions remain separate.
