# Working on Ariel

Start with `ariel guide` and `ariel -C STUDY next`. Reuse user-supplied information.
Every operational command returns one versioned JSON envelope; failures return a
structured error and a nonzero exit code. `--help` is conventional CLI help.

The implementation supports rent, goods, bivalued chores, credit, and fare. Keep the mathematical
engine independent of EDSL and network access. New problem types need their own
assumptions, references, solvers, verification, and examples.

Use EDSL for both human and simulated participation. Preserve original Results,
participant/field identity, instruments, model metadata, and source labels.
Authored fixtures and EDSL's test model are fixtures, never LLM or human evidence.
Field building is offline; execution and Humanize delivery are explicit external
`ep` actions within the user's authorization. Never display credentials.

Keep submitted valuations and post-allocation reactions separate. Report the
scope of numerical checks, solver optimality, and rounding effects accurately.
New responses invalidate old derived results; preserve the old records. Never
edit `.ariel/` bookkeeping manually or overwrite a report or field package.

Development checks: `python -m pytest -q`, `python -m compileall -q ariel`, and
`python -m build --no-isolation` when build dependencies are available.
