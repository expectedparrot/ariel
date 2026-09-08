from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import random
import pytest
from ariel.applications import example
from ariel.common import ArielError,validate_spec,validate_preferences
from ariel.domains import solve,verify
from ariel.credit import shares


@pytest.mark.parametrize('kind',['goods','chores','credit','fare'])
def test_worked_examples(kind):
    spec,values=example(kind)
    result=solve(spec,values)
    assert result['verification']['passed'] and verify(spec,values,result)['passed']
    if kind=='goods': assert result['bundles']=={'alice':['desk','lamp'],'bob':['bike'],'claire':['chair','rug']}
    if kind=='credit': assert result['exact_shares']=={'alice':'2/5','bob':'3/10','claire':'1/5','david':'1/10'}
    if kind=='fare': assert result['exact_payments']=={'alice':'5/3','bob':'11/3','claire':'20/3'}


def test_goods_zero_utilities_and_exact_large_products():
    spec,_=example('goods'); spec['items']=spec['items'][:2]
    values={p['id']:{i['id']:0 for i in spec['items']} for p in spec['participants']}
    assert solve(spec,values)['verification']['passed']
    values['alice']['desk']=1000000; values['bob']['bike']=1000000
    result=solve(spec,values)
    assert result['bundles']['claire']==[]
    assert result['solver']['objective']==[2,1000000000000]
    result['bundles']['bob'].append('desk')
    with pytest.raises(ArielError): verify(spec,values,result)


def test_goods_mnw_matches_separate_small_oracle():
    spec,_=example('goods'); spec['participants']=spec['participants'][:2]; spec['items']=spec['items'][:3]
    rng=random.Random(7); names=['alice','bob']; items=[i['id'] for i in spec['items']]
    for _ in range(20):
        values={p:{i:rng.randint(1,9) for i in items} for p in names}
        products=[]
        for chosen in product([0,1],repeat=3):
            a=sum(values['alice'][i] for i,c in zip(items,chosen) if c==0)
            b=sum(values['bob'][i] for i,c in zip(items,chosen) if c==1)
            products.append(a*b)
        result=solve(spec,values)
        assert result['solver']['objective'][1]==max(products)


def test_all_two_person_three_chore_binary_profiles():
    spec,_=example('chores'); spec['participants']=spec['participants'][:2]; spec['items']=spec['items'][:3]
    names=['alice','bob']; items=[i['id'] for i in spec['items']]
    for costs in product([1,3],repeat=6):
        values={p:dict(zip(items,costs[3*j:3*j+3])) for j,p in enumerate(names)}
        result=solve(spec,values)
        assert result['verification']['ef1'] and result['verification']['pareto_optimal']
    values={p:{i:1 for i in items} for p in names}
    bad={'bundles':{'alice':items,'bob':[]}}
    assert not verify(spec,values,bad)['ef1']


def test_credit_consensus_impartiality_and_nonconsensus():
    rng=random.Random(8)
    for n in [3,4,5,6]:
        names=[f'p{i}' for i in range(n)]; consensus={p:i+1 for i,p in enumerate(names)}
        values={p:{q:consensus[q] for q in names if q!=p} for p in names}
        assert shares(values)=={p:F(consensus[p],sum(consensus.values())) for p in names}
        for _ in range(10):
            values={p:{q:rng.randint(1,100) for q in names if q!=p} for p in names}
            original=shares(values)
            assert sum(original.values())<=1 and all(v>=0 for v in original.values())
            if n>=4: assert sum(original.values())==1
            for p in names:
                changed=deepcopy(values); changed[p]={q:rng.randint(1,100) for q in names if q!=p}
                assert shares(changed)[p]==original[p]
    values={'a':{'b':1,'c':2},'b':{'a':2,'c':1},'c':{'a':1,'b':2}}
    assert sum(shares(values).values())<1


def test_fare_reports_failures_without_claiming_arbitrary_costs_are_fair():
    spec,values=example('fare')
    spec['coalition_costs']={k:(0 if not k else 6 if k=='alice|bob|claire' else 1) for k in spec['coalition_costs']}
    result=solve(spec,values)
    assert result['verification']['passed']
    assert not result['verification']['individual_rationality']
    assert not result['verification']['core'] and result['warnings']
    result['settlement_payments']['alice']+=0.01
    assert not verify(spec,values,result)['passed']


def test_fares_reject_fractional_cents_before_rounding():
    spec,values=example('fare')
    spec['coalition_costs']['alice']=4.999999999
    with pytest.raises(ArielError,match='cents'): solve(spec,values)
    spec['coalition_costs']['alice']=4.99
    result=solve(spec,values)
    assert result['verification']['settlement']['budget_balanced']


def test_credit_instrument_versions_preserve_relative_weights():
    from ariel.applications import decode
    spec,_=example('credit')
    legacy=[{'participant_id':p['id'],'answers':{'assessments':[500,300,200],'valuation_reason':'Fixture weights.'}} for p in spec['participants']]
    current=[{'participant_id':p['id'],'answers':{'peer_0':50,'peer_1':30,'peer_2':20,'valuation_reason':'Fixture weights.'}} for p in spec['participants']]
    assert shares(decode(spec,legacy))==shares(decode(spec,current))
    current[0]['answers']['peer_0']=1.5
    with pytest.raises(ArielError): decode(spec,current)
    current[0]['answers']['peer_0']=1001
    with pytest.raises(ArielError): decode(spec,current)


@pytest.mark.parametrize('kind',['goods','chores','credit','fare'])
def test_domain_constraints_are_not_ignored(kind):
    spec,values=example(kind); spec['hard_budget']=10
    with pytest.raises(ArielError): validate_spec(spec)
    spec,values=example(kind)
    if kind=='goods': spec['items']*=3
    elif kind=='chores': values['alice']['dishes']=2
    elif kind=='credit': values['alice']['alice']=100
    else: del spec['coalition_costs']['alice|bob']
    with pytest.raises(ArielError):
        validate_spec(spec); validate_preferences(spec,values)
