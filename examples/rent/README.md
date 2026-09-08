# Three-roommate rent division

`study.json` defines three fictional simulated roommates and three described rooms.
`fixture-valuations.json` contains authored values for the offline demonstration.
Run `ariel demo NEW_DIRECTORY` to generate that demonstration with a saved report.

## Live EDSL pilot — September 8, 2026

The `live-pilot/` directory contains an actual `gpt-4o-mini` run, not the authored
fixture. Six native Results packages preserve the preference and reaction rounds
for all three subjects. `live-pilot/pilot.json` records the complete inputs,
answers, numerical output, model metadata, job identifiers, and artifact hashes.

| Subject | Garden valuation | Large-room valuation | Quiet-room valuation | Assignment | Monthly rent | Fairness rating | Acceptance |
| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |
| Alice | $1,200 | $0 | $1,800 | Garden | $700 | 2/7 | Reject |
| Bob | $900 | $1,200 | $900 | Large | $700 | 2/7 | Reject |
| Claire | $900 | $0 | $2,100 | Quiet | $1,600 | 5/7 | Reject |

The assigned room gives each participant utility of $500. No participant would
prefer another room at its assigned price according to the submitted valuations.
Payments sum to $3,000, and no rounding adjustment is needed.

All 15 expected answers were returned. The six remote jobs reported a total
cost of $0.0012. Model prose contains inconsistent reasoning—for example, Alice
objects that her payment is too low. The raw responses are preserved unchanged.
This is a workflow demonstration of model behavior, not a human validation study.

The full local project and HTML report created during development are under
`work/simulated/`. To run a new study, use `ariel example NEW_DIRECTORY`, build
fielding artifacts, and follow `ariel -C NEW_DIRECTORY next`. Do not import these
saved responses into a new field round: their identities refer to the original
instruments. To recompute the mathematical result without inference, load the
`study` and `preferences` fields from `pilot.json` and call `ariel.rent.solve`.

A [rephrased follow-up round](rephrased-reactions/README.md) keeps the same
allocation and valuations, clarifies payment direction, and adds comprehension
checks. Alice and Claire accepted in that round; Bob still rejected.
