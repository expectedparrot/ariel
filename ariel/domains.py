"""Input contracts and dispatch for the additional fair-division applications."""
from itertools import combinations
from fractions import Fraction
from .common import identifier, number, require

TYPES = ('goods', 'chores', 'credit', 'fare')


def ids(spec):
    return sorted(p['id'] for p in spec['participants'])


def coalitions(pids):
    return [tuple(c) for n in range(len(pids)+1) for c in combinations(pids, n)]


def coalition_key(c):
    return '|'.join(sorted(c))


def validate_spec(spec):
    kind = spec['type']
    allowed = {'type','title','description','participants'} | {
        'goods': {'items'}, 'chores': {'items','difficult_cost'},
        'credit': set(), 'fare': {'coalition_costs','currency','cost_source'}
    }[kind]
    require(not set(spec)-allowed, 'Unsupported specification fields.', details={'unknown_fields': sorted(set(spec)-allowed)})
    for key in ('title','description'):
        require(isinstance(spec.get(key,''),str), f'{key} must be a string.')
    ps = spec.get('participants')
    require(isinstance(ps,list) and (3 if kind=='credit' else 2) <= len(ps) <= (7 if kind=='fare' else 12), 'Unsupported participant count.')
    seen=set()
    for p in ps:
        require(isinstance(p,dict) and not set(p)-{'id','name','kind','persona'}, 'Unsupported participant fields.')
        identifier(p.get('id')); require(p['id'] not in seen, 'Duplicate participant ID.'); seen.add(p['id'])
        require(p.get('kind') in {'simulated','human'}, 'Specify human or simulated participants.')
        for key in ('name','persona'):
            require(isinstance(p.get(key,''),str), f'{key} must be a string.')
        require(p['kind']!='simulated' or bool(p.get('persona','').strip()), 'Simulated participants need a persona.')
    if kind in {'goods','chores'}:
        items=spec.get('items'); require(isinstance(items,list) and 1 <= len(items) <= 30, 'Supply 1–30 indivisible items.')
        seen=set()
        for item in items:
            require(isinstance(item,dict) and not set(item)-{'id','name','description'}, 'Unsupported item fields.')
            identifier(item.get('id')); require(item['id'] not in seen, 'Duplicate item ID.'); seen.add(item['id'])
            require(all(isinstance(item.get(k,''),str) for k in ('name','description')), 'Item descriptions must be strings.')
        limit = 100000 if kind=='goods' else 10000
        require(len(ps)**len(items) <= limit, f'Exact {kind} search supports at most {limit} possible assignments.', 'computational_limit')
        if kind=='chores':
            require(1 < number(spec.get('difficult_cost')) <= 1000 and spec['difficult_cost']==int(spec['difficult_cost']), 'Chore costs must use 1 and a common integer difficult_cost > 1.')
    if kind=='fare':
        require(isinstance(spec.get('currency','USD'),str) and isinstance(spec.get('cost_source'),str) and bool(spec['cost_source'].strip()), 'Supply currency and a cost_source describing where coalition fares came from.')
        cs=spec.get('coalition_costs'); expected={coalition_key(c) for c in coalitions(ids(spec))}
        require(isinstance(cs,dict) and set(cs)==expected, 'Supply a cost for every coalition, including the empty key.')
        for v in cs.values():
            require(0 <= number(v) <= 1e9 and (Fraction(str(v))*100).denominator == 1, 'Coalition fares must be nonnegative amounts in cents.')
        require(cs['']==0 and cs[coalition_key(ids(spec))]>0, 'Empty coalition must cost zero; total fare must be positive.')
        for c in coalitions(ids(spec)):
            for p in set(ids(spec))-set(c):
                require(cs[coalition_key(c)] <= cs[coalition_key((*c,p))], 'Coalition fares must be monotone.')
    return spec


def validate_preferences(spec, values):
    kind=spec['type']; pids=ids(spec)
    require(isinstance(values,dict) and set(values)==set(pids), 'Responses must cover every participant exactly once.')
    for pid,row in values.items():
        if kind=='fare':
            require(row=={'confirmed': True} and type(row['confirmed']) is bool, 'Each passenger must confirm the supplied fare inputs; corrections require a new specification.')
            continue
        keys=({p for p in pids if p!=pid} if kind=='credit' else {i['id'] for i in spec['items']})
        require(isinstance(row,dict) and set(row)==keys, 'Response fields must match every item or every OTHER contributor.')
        for value in row.values():
            v=number(value)
            require(v==int(v) and 0 <= v <= 1000000, 'Use integer values between 0 and 1000000.')
            if kind=='credit': require(v>0, 'Credit assessments must be strictly positive; self-assessments are not accepted.')
            if kind=='chores': require(v in {1,spec['difficult_cost']}, 'Chore costs must be 1 or the common difficult_cost.')
    return values


def engine(kind):
    from . import goods, chores, credit, fare
    return {'goods':goods,'chores':chores,'credit':credit,'fare':fare}[kind]


def solve(spec, values):
    return engine(spec['type']).solve(spec,values)


def verify(spec, values, allocation):
    return engine(spec['type']).verify(spec,values,allocation)
