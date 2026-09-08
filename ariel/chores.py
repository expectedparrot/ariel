"""Exact EF1 + Pareto search for bounded common-bivalued chore instances."""
from .common import require
from .domains import validate_spec,validate_preferences
from .items import allocations,check,dominated
REFERENCE='https://arxiv.org/abs/2110.11285'


def solve(spec,values):
    validate_spec(spec); validate_preferences(spec,values)
    candidates=[]; count=0
    for bundles,costs in allocations(spec,values):
        count+=1
        if check(spec,values,bundles,True)['ef1']: candidates.append((sum(costs.values()),bundles))
    candidates.sort(key=lambda x:x[0])
    selected=next((b for _,b in candidates if not dominated(spec,values,b,True)),None)
    require(selected is not None,'No EF1 and Pareto-optimal allocation found.','infeasible')
    result={'method':'chores-bivalued-exhaustive-v1','bundles':selected,'solver':{'optimality':'exhaustive feasibility and Pareto search','assignments_examined':count},
      'assumptions':['Indivisible chores with additive positive costs.','Each cost is 1 or the same integer difficult_cost > 1; lower cost is better.','Bounded exact search, not an implementation of the cited paper’s polynomial algorithm.','EF1 removes a chore from the envious participant’s OWN bundle.'], 'reference':REFERENCE,'warnings':[]}
    result['verification']=verify(spec,values,result)
    require(result['verification']['passed'],'Chore allocation failed verification.','verification_failed')
    return result


def verify(spec,values,result):
    out=check(spec,values,result['bundles'],True); out['pareto_optimal']=not dominated(spec,values,result['bundles'],True)
    out['passed']=out['feasible'] and out['ef1'] and out['pareto_optimal']
    out['scope']='Exact integer checks of EF1 and exhaustive Pareto-dominance search within the stated bivalued domain; no MMS claim.'
    return out
