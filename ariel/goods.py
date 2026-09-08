"""Exact maximum Nash welfare for bounded additive indivisible-goods instances."""
from math import prod
from .common import require
from .domains import validate_spec,validate_preferences
from .items import allocations,check,dominated
REFERENCE='https://www.cs.toronto.edu/~nisarg/papers/mnw.pdf'


def solve(spec,values):
    validate_spec(spec); validate_preferences(spec,values)
    best=None; selected=None; count=0
    for bundles,u in allocations(spec,values):
        count+=1
        # Zero-utility recipients receive nothing unless all values are zero.
        if any(u[p]==0 and bundles[p] for p in u) and any(u.values()): continue
        key=(sum(v>0 for v in u.values()),prod(v for v in u.values() if v>0))
        if best is None or key>best: best=key; selected=bundles
    result={'method':'goods-mnw-exhaustive-v1','bundles':selected,'solver':{'optimality':'exact exhaustive search','assignments_examined':count,'objective':list(best)},
        'assumptions':['Indivisible goods, additive nonnegative integer values, equal entitlements.','First maximize the number of positive-utility recipients, then their utility product.','No payments or fractional goods; exact search is bounded to 100000 assignments.'], 'reference':REFERENCE,'warnings':[]}
    result['verification']=verify(spec,values,result)
    require(result['verification']['passed'],'Goods allocation failed verification.','verification_failed')
    return result


def verify(spec,values,result):
    out=check(spec,values,result['bundles']); out['pareto_optimal']=not dominated(spec,values,result['bundles'])
    out['passed']=out['feasible'] and out['ef1'] and out['pareto_optimal']
    out['scope']='Exact integer EF1 checks and exhaustive Pareto-dominance search. MNW optimality is established by the solver enumeration, not independently reoptimized here.'
    return out
