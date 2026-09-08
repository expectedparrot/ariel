"""Finite allocation enumeration and independent bundle checks."""
from itertools import product
from .common import require
from .domains import ids, validate_spec, validate_preferences


def allocations(spec, values):
    pids=ids(spec); items=sorted(i['id'] for i in spec['items'])
    for owners in product(pids,repeat=len(items)):
        bundles={p:[] for p in pids}
        for item,p in zip(items,owners): bundles[p].append(item)
        utilities={p:sum(int(values[p][i]) for i in bundles[p]) for p in pids}
        yield bundles,utilities


def check(spec,values,bundles,chores=False):
    validate_spec(spec); validate_preferences(spec,values)
    pids=ids(spec); items={i['id'] for i in spec['items']}
    require(isinstance(bundles,dict) and set(bundles)==set(pids), 'Bundles must cover every participant.')
    require(all(isinstance(b,list) and all(isinstance(i,str) for i in b) for b in bundles.values()), 'Bundles must be lists of item IDs.')
    flat=[i for b in bundles.values() for i in b]
    require(len(flat)==len(items) and set(flat)==items, 'Every item must be allocated exactly once.')
    comparisons=[]
    for p in pids:
        own=sum(values[p][i] for i in bundles[p])
        for q in pids:
            other=sum(values[p][i] for i in bundles[q])
            removable=bundles[p] if chores else bundles[q]
            largest=max((values[p][i] for i in removable),default=0)
            envy=own-other if chores else other-own
            comparisons.append({'participant':p,'other':q,'own':own,'other_bundle':other,'envy':max(0,envy),'envy_after_one_removal':max(0,envy-largest)})
    return {'feasible':True,'envy_free':all(c['envy']==0 for c in comparisons),
            'ef1':all(c['envy_after_one_removal']==0 for c in comparisons),'comparisons':comparisons}


def dominated(spec,values,bundles,chores=False):
    own={p:sum(values[p][i] for i in bundles[p]) for p in ids(spec)}
    for _,u in allocations(spec,values):
        weak=all(u[p]<=own[p] if chores else u[p]>=own[p] for p in own)
        strict=any(u[p]<own[p] if chores else u[p]>own[p] for p in own)
        if weak and strict: return True
    return False
