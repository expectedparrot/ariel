# Ariel design notes

The package covers five applications with complete simulated-subject loops.
The architecture draws on the neighboring Green, Treffen, MCDA, and Roth
packages: conversational problem definition, state-aware CLI guidance, native
EDSL handoffs, immutable evidence, and local mathematical computation.

## Responsibilities

| Component | Responsibility |
| --- | --- |
| Calling agent | Elicit missing study inputs, explain assumptions, operate the CLI, interpret results |
| EDSL | Human survey delivery or model participation; typed responses and original Results |
| `common.py` | Explicit study and preference validation |
| `store.py` | Content-checked records and dependency-aware current state |
| `rent.py` | Assignment, price optimization, independent feasibility/envy checks, cent rounding |
| `domains.py` | Application-specific contracts and dispatch |
| `goods.py`, `chores.py`, `items.py` | Exact assignment enumeration, additive utilities/costs, EF1 and Pareto checks |
| `credit.py` | Exact rational impartial division; three-person residuals and four-or-more-person residual averaging |
| `fare.py` | Exact Shapley subset formula, independent permutation checks, cent rounding |
| `applications.py` | Additional worked examples, typed instruments, and reports |
| `fielding.py` | Offline instruments, participant identity, full-round ingestion, provenance |
| `report.py` | Numerical comparisons, allocation evidence, separately labeled reactions |
| `cli.py` | Versioned JSON contract and actionable next steps |

## Participation and interpretation

Human, LLM, and fixture response sources remain distinct. A mixed study specifies
the participation mode of each subject. Instrument question types and numerical
scales match across sources. Model-assisted valuation confirmation and calibrated
digital twins are possible future features; they are not implied by a persona.

Mathematical fairness is evaluated against the frozen submitted valuations.
Subjective acceptance is measured in a separate round linked to the exact saved
allocation and any rounded payment proposal. LLM reactions describe model behavior;
they are not a validation of human satisfaction.

## Method expansion

| Application | Implemented method | Required care |
| --- | --- | --- |
| Goods | Maximum Nash welfare for additive nonnegative values | Zero utilities; solver optimality; EF1 verification; computational limits |
| Credit | Impartial division of a dollar | Participant-count restrictions; inconsistent reports; no post-hoc renormalization that breaks impartiality |
| Fare | Shapley cost allocation | Explicit coalition costs; routing as a separate input provider; exact vs sampled estimates |
| Chores | Exhaustive EF1 and Pareto search in a common bivalued domain | Integer costs 1 or p; bounded examples, not the published polynomial algorithm |

Goods search first maximizes the number of positive-utility recipients, then
their exact integer utility product. Zero-utility recipients get no items when
positive utility is possible; all-zero instances are handled separately. The
verifier enumerates possible Pareto improvements and checks EF1 directly.

Credit uses the canonical three-person ratio formula. With at least four
people, it computes arithmetic-mean peer ratios for each residual recipient and
averages those divisions (equations 15–17 of de Clippel et al.). Ratios comparing
against the residual recipient remain in the denominators. Exact fractions
preserve accounting and leave the three-person unallocated remainder explicit.
Tests check consensus and own-report invariance; these tests are not a new
proof of impartiality.

Fare accepts externally supplied cent-valued monotone costs for every subset,
including the zero-cost empty group. The subset formula computes exact shares;
an independent implementation averages marginal costs over all permutations.
Solo-fare bounds and the core are reported instance properties, not acceptance
conditions or guarantees for arbitrary monotone tables. Largest-remainder cent
rounding preserves the total and gets separate fairness checks.

Every method should own its input model and verification logic. A generic
`fair: true` field would conceal differences between envy-freeness, EF1,
impartiality, efficiency, and budget balance.

## References and version scope

The live Spliddit site was unavailable during the initial review. The public
repository and primary papers establish documented methods, not a verified
snapshot of the deployed service. Spliddit's algorithms have changed over time;
in particular, older chores descriptions should not define a modern contract.

- Rent: [Gal et al., 2017](https://procaccia.info/wp-content/uploads/2017/11/rent.pdf).
- Goods: [Caragiannis et al., The Unreasonable Fairness of Maximum Nash Welfare](https://www.cs.toronto.edu/~nisarg/papers/mnw.pdf).
- Credit: [de Clippel, Moulin, and Tideman, Impartial Division of a Dollar](https://geoffroydeclippel.net/Publications%20PDFs/Impartial%20Division.pdf).
- Chores: [Ebadian, Peters, and Shah, How to Fairly Allocate Easy and Difficult Chores](https://arxiv.org/abs/2110.11285).
- Fare: [Chen et al., Getting Your Fare Share](https://agt2017.net.technion.ac.il/files/2017/07/AGTIJCAI2017_paper_8_ChenLPWZ.pdf) and [Spliddit application description](https://github.com/nisarg89/spliddit/blob/master/app/views/splitting_fare_instances/index.html.erb).

The rent implementation is written from the mathematical formulation using
SciPy's assignment and HiGHS LP interfaces. It does not require a commercial
optimization license or copy Spliddit's application source.
