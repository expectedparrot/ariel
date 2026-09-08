"""Impartial division: canonical three-person rule and exact residual averaging."""
from fractions import Fraction as F
from .common import require
from .domains import ids,validate_spec,validate_preferences
REFERENCE='https://geoffroydeclippel.net/Publications%20PDFs/Impartial%20Division.pdf'


def shares(values):
    people=sorted(values); n=len(people)
    def ratio(j,i,excluded=()):
        raters=[k for k in people if k not in {i,j,*excluded}]
        return sum((F(int(values[k][j]),int(values[k][i])) for k in raters),F(0))/len(raters)
    if n==3:
        return {i:1/(1+sum((ratio(j,i) for j in people if j!=i),F(0))) for i in people}
    result={i:F(0) for i in people}
    for residual in people:
        division={i:1/(1+sum((ratio(j,i,(residual,)) for j in people if j!=i),F(0))) for i in people if i!=residual}
        division[residual]=1-sum(division.values())
        for i in people: result[i]+=division[i]/n
    return result


def solve(spec,values):
    validate_spec(spec); validate_preferences(spec,values)
    portions=shares(values); unused=1-sum(portions.values())
    result={'method':'credit-impartial-ratios-v1','shares':{p:float(s) for p,s in portions.items()},
        'exact_shares':{p:str(s) for p,s in portions.items()},'unallocated_share':float(unused),'exact_unallocated_share':str(unused),
        'solver':{'optimality':'closed-form exact rational evaluation','rule':'canonical three-person' if len(portions)==3 else 'arithmetic-mean ratios, residual averaging (equations 15–17)'},
        'assumptions':['Every contributor assesses only the other contributors with strictly positive integer weights.','Weights represent relative contributions; no self-assessment or automatic normalization of resulting shares.','Three contributors may leave credit unallocated when reports disagree. Four or more use an exact residual-averaging rule.','Impartiality applies to exact shares; rounded display percentages are not a separate allocation rule.'],
        'reference':REFERENCE,'warnings':['Some credit remains unallocated; normalizing would destroy impartiality.'] if unused else []}
    result['verification']=verify(spec,values,result)
    require(result['verification']['passed'],'Credit result failed verification.','verification_failed')
    return result


def verify(spec,values,result):
    validate_spec(spec); validate_preferences(spec,values)
    require(set(result['exact_shares'])==set(ids(spec)), 'Credit shares must cover every contributor.')
    portions={p:F(s) for p,s in result['exact_shares'].items()}; unused=F(result['exact_unallocated_share'])
    formula=portions==shares(values)
    accounting=sum(portions.values())+unused==1
    numeric=all(abs(result['shares'][p]-float(s))<=1e-12 for p,s in portions.items()) and abs(result['unallocated_share']-float(unused))<=1e-12
    nonnegative=unused>=0 and all(s>=0 for s in portions.values())
    full=sum(portions.values())==1
    return {'passed':formula and accounting and numeric and nonnegative and (len(portions)==3 or full),
        'accounted_for':accounting,'fully_allocated':full,'nonnegative':nonnegative,'formula_matches':formula,
        'scope':'Exact rational accounting and rule recomputation. Impartiality follows from excluding a person’s own report from their exact share; this is not a finite-data proof of all strategic properties.'}
