# Fare example

Run `ariel demo fare-demo --type fare` and open `fare-demo/report/index.html`.

`study.json` defines an authored fictional problem and `fixture-valuations.json` contains authored fixture inputs, not human or LLM evidence. Use `ariel guide --type fare` for the input contract and `ariel -C STUDY next` for the EDSL participation workflow.

See [method assumptions and references](../../DESIGN.md).

## Live simulated pilot

A completed `gpt-4o-mini` / OpenAI EDSL trial is preserved in [live-pilot](live-pilot/summary.json), including original Results, instruments, models, and execution receipts. These are fictional LLM participants, not humans. The final input and reaction rounds returned 15 expected answers. Mathematical checks passed; reactions remain separate.

All three initial respondents requested corrections after confusing coalition trip totals with individual payments. Those original Results remain under `initial-attempt`; Ariel refused to allocate from them. A revised study and instrument explained the same authored cost table as whole-vehicle costs before allocation. All three confirmed those inputs. Confirmation does not establish real-world fare accuracy, and this rephrasing trial is not an unbiased acceptance estimate.
