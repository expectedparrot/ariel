"""Exact Shapley fare shares for an explicit complete coalition-cost table."""
from fractions import Fraction as F
from itertools import permutations
from math import factorial
from .common import require
from .domains import ids,coalitions,coalition_key,validate_spec,validate_preferences
REFERENCE='https://agt2017.net.technion.ac.il/files/2017/07/AGTIJCAI2017_paper_8_ChenLPWZ.pdf'


def costs(spec):
    return {k:F(str(v)) for k,v in spec['coalition_costs'].items()}


def rounded(portions,total):
    cents={p:int(s*100) for p,s in portions.items()}
    remainder=int(total*100)-sum(cents.values())
    for p in sorted(portions,key=lambda p:(-(portions[p]*100-cents[p]),p))[:remainder]: cents[p]+=1
    return {p:v/100 for p,v in cents.items()}


def solve(spec,values):
    validate_spec(spec); validate_preferences(spec,values)
    people=ids(spec); n=len(people); cs=costs(spec); portions={p:F(0) for p in people}
    for p in people:
        for c in coalitions([q for q in people if q!=p]):
            weight=F(factorial(len(c))*factorial(n-len(c)-1),factorial(n))
            portions[p]+=weight*(cs[coalition_key((*c,p))]-cs[coalition_key(c)])
    total=cs[coalition_key(people)]
    result={'method':'fare-shapley-exact-v1','payments':{p:float(s) for p,s in portions.items()},
        'exact_payments':{p:str(s) for p,s in portions.items()},'settlement_payments':rounded(portions,total),
        'total_fare':float(total),'solver':{'optimality':'exact rational subset formula','coalitions':len(cs)},
        'assumptions':['Complete nonnegative monotone coalition fares supplied externally; no routing or live fare API is called.','A coalition cost is what that subset would pay alone for the same trip model.','Shapley payments average each passenger’s marginal cost across all joining orders.','Individual rationality and coalition stability are checked for these inputs, not guaranteed for arbitrary tables.'],
        'reference':REFERENCE,'warnings':[]}
    result['verification']=verify(spec,values,result)
    require(result['verification']['passed'],'Fare result failed verification.','verification_failed')
    if not result['verification']['individual_rationality']: result['warnings'].append('At least one exact share exceeds that passenger’s solo fare for the supplied costs.')
    if not result['verification']['settlement']['core']: result['warnings'].append('The rounded division is not stable against every coalition for the supplied costs.')
    return result


def verify(spec,values,result):
    validate_spec(spec); validate_preferences(spec,values)
    people=ids(spec); cs=costs(spec); total=cs[coalition_key(people)]
    require(set(result['exact_payments'])==set(people) and set(result['settlement_payments'])==set(people), 'Payments must cover every passenger.')
    exact={p:F(v) for p,v in result['exact_payments'].items()}
    # Independent permutation implementation, rather than reuse the subset formula.
    expected={p:F(0) for p in people}
    for order in permutations(people):
        prior=[]
        for p in order:
            expected[p]+=cs[coalition_key(prior+[p])]-cs[coalition_key(prior)]
            prior.append(p)
    expected={p:v/factorial(len(people)) for p,v in expected.items()}
    def checks(payments):
        return {'budget_balanced':sum(payments.values())==total,'nonnegative':all(v>=0 for v in payments.values()),
            'individual_rationality':all(payments[p]<=cs[p] for p in people),
            'core':all(sum(payments[p] for p in c)<=cs[coalition_key(c)] for c in coalitions(people))}
    out=checks(exact); settlement={p:F(str(v)) for p,v in result['settlement_payments'].items()}
    out['settlement']=checks(settlement); out['shapley_matches']=exact==expected
    out['rounded_as_specified']=result['settlement_payments']==rounded(exact,total)
    out['display_matches']=set(result['payments'])==set(people) and all(abs(result['payments'][p]-float(exact[p]))<=1e-12 for p in people) and result['total_fare']==float(total)
    out['passed']=out['budget_balanced'] and out['nonnegative'] and out['shapley_matches'] and out['rounded_as_specified'] and out['display_matches']
    out['scope']='Exact rational verification by every joining permutation, accounting, individual rationality and all coalitions; cent rounding checked separately.'
    return out
