# Rephrased reaction pilot

This round holds fixed the original model (`gpt-4o-mini`, temperature 0.5),
personas, room valuations, assignment, and rent. It uses fresh responses to
reaction instrument v2; subjects were not shown their earlier rejections.

The revised instrument explicitly says that tenants **pay** rent and that net
benefit is room value minus rent. It removes the suggestion to be dissatisfied,
asks two comprehension questions, and defines rejection as requesting continued
discussion without a guaranteed alternative offer. Each decision sees the prior
fairness rating; the final explanation sees the actual rating and decision.
No question tells subjects to accept or announces that the allocation is fair.

| Subject | Original rating | Original decision | Revised rating | Revised decision | Payment direction | Net benefit |
| --- | ---: | --- | ---: | --- | --- | ---: |
| Alice | 2/7 | Reject | 7/7 | Accept | Correct | $500, correct |
| Bob | 2/7 | Reject | 2/7 | Reject | Correct | $500, correct |
| Claire | 5/7 | Reject | 5/7 | Accept | Correct | $500, correct |

Alice and Claire now cite their positive net benefit in accepting. Bob still
objects to unequal payments and repeats the claim that his own rent is too low.
His later explanation also raises street noise as a significant concern, despite
his persona saying he tolerates it well. Correct answers to the comprehension
checks therefore do not establish consistently applied preferences or reasoning.

`comparison.json` preserves both rounds' answers and the revised round's direct
question comments and comprehension scores. `alice.ep`, `bob.ep`, and `claire.ep`
are the original native EDSL Results. The matching `*-survey.json` files contain
the exact revised instruments. The original round remains in `../live-pilot/`.

The revised round returned all 15 answers and reported $0.0015 in remote cost.
This three-subject comparison changes several instrument features together and
uses fresh stochastic responses. It is suggestive, not an isolated causal test
of wording or a validation of human behavior.

The saved local organizer report is `work/simulated/report-v2/index.html`.
