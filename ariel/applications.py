"""Examples, EDSL instruments and organizer reports for non-rent applications."""
import html
import json
from pathlib import Path
from .common import file_hash,number,require,write_json
from .domains import ids,coalitions,coalition_key,verify,validate_preferences


def example(kind):
    names=['alice','bob','claire']+(['david'] if kind=='credit' else [])
    spec={'type':kind,'title':{'goods':'Divide household goods','chores':'Share weekly chores','credit':'Share project credit','fare':'Split a shared ride'}[kind],
        'description':'A fictional worked example of fair division.',
        'participants':[{'id':p,'name':p.title(),'kind':'simulated','persona':f'You are {p.title()}. Explain your own judgments honestly and do not invent others’ preferences.'} for p in names]}
    if kind=='goods':
        spec['items']=[{'id':i,'name':i.title(),'description':d} for i,d in [('desk','Work desk'),('bike','City bicycle'),('lamp','Reading lamp'),('rug','Living room rug'),('chair','Armchair')]]
        rows=[[450,100,200,100,150],[100,500,50,200,150],[200,100,150,300,250]]
        values={p:dict(zip([i['id'] for i in spec['items']],row)) for p,row in zip(names,rows)}
    elif kind=='chores':
        spec['difficult_cost']=3
        spec['items']=[{'id':i,'name':i.title(),'description':f'One weekly {i} task.'} for i in ['dishes','laundry','bathroom','vacuum','shopping']]
        rows=[[1,3,3,1,3],[3,1,3,3,1],[3,3,1,1,3]]
        values={p:dict(zip([i['id'] for i in spec['items']],row)) for p,row in zip(names,rows)}
    elif kind=='credit':
        contributions=dict(zip(names,[4,3,2,1]))
        values={p:{q:contributions[q]*10 for q in names if q!=p} for p in names}
        spec['description']='Four fictional collaborators divide project credit. Alice led analysis, Bob built software, Claire collected data, and David edited the report.'
    else:
        distances=dict(zip(names,[5,9,12]))
        spec.update(currency='USD',cost_source='Authored line-route example: shared origin, destinations at 5, 9 and 12 cost units. A subset pays its farthest distance.',
                    coalition_costs={coalition_key(c):max((distances[p] for p in c),default=0) for c in coalitions(names)})
        values={p:{'confirmed':True} for p in names}
    return spec,values


def survey(module,spec,participant,stage,run=None,values=None,history=None):
    kind=spec['type']; pid=participant['id']
    context=f"{spec.get('title',kind)}\n{spec.get('description','')}\nYou are {participant.get('name',pid)}.\n"
    if stage=='preferences':
        if kind=='fare':
            context+=f"Supplied TOTAL trip costs in {spec.get('currency','USD')}: {spec['coalition_costs']}. Source: {spec['cost_source']}. Each key names the passengers taking a trip; the empty key is nobody. These are costs for the whole vehicle, NOT proposed payments by individual passengers. No individual payments have been computed yet. For example, a pair costing 9 means their entire shared trip costs 9, not that each pays 9. When destinations are on one line, dropping someone along the route need not increase the vehicle's total distance.\n"
            first=module.QuestionMultipleChoice(question_name='input_confirmation',question_text=context+'Can these explicitly hypothetical total trip costs be used as inputs to calculate a division? This question checks the trip inputs, not whether you accept a payment proposal. You will assess that separately after calculation. Select needs_correction if an input requires correction; do not invent live travel estimates.',question_options=['confirmed','needs_correction'])
        elif kind=='credit':
            peers=[p['id'] for p in spec['participants'] if p['id']!=pid]
            context+='Give each OTHER contributor a positive integer weight from 1 to 1000 on the same scale. Only ratios matter: 20 means twice the contribution of 10. The weights do not need to sum to any fixed total. Do not assess yourself.\n'
            questions=[module.QuestionNumerical(question_name=f'peer_{i}',question_text=context+f'What weight do you give {peer}?',min_value=1,max_value=1000) for i,peer in enumerate(peers)]
            recorded='; '.join(peer+': {{ peer_'+str(i)+'.answer }}' for i,peer in enumerate(peers))
            questions.append(module.QuestionFreeText(question_name='valuation_reason',question_text=context+'Your recorded weights are '+recorded+'. Explain your relative assessments briefly.'))
            return module.Survey(questions)
        elif kind=='chores':
            context+='\n'.join(f"{i['id']}: {i.get('description','')}" for i in spec['items'])
            questions=[module.QuestionMultipleChoice(question_name=f"cost_{index}",question_text=context+f"\nFor you, is {item['id']} easy (cost 1) or difficult (cost {spec['difficult_cost']})? Costs add across chores; lower is better.",question_options=['easy','difficult']) for index,item in enumerate(spec['items'])]
            questions.append(module.QuestionFreeText(question_name='valuation_reason',question_text=context+'\nExplain which chores you find easy or difficult, using your own preferences.'))
            return module.Survey(questions)
        else:
            options=[p['id'] for p in spec['participants'] if p['id']!=pid] if kind=='credit' else [i['id'] for i in spec['items']]
            if kind=='goods':
                context+='\n'.join(f"{i['id']}: {i.get('description','')}" for i in spec['items'])
                instruction='Allocate exactly 1000 integer value points across these indivisible goods. Values add across items; these are not prices. Zero values are permitted.'
            else:
                instruction='Allocate exactly 1000 integer contribution points across the OTHER contributors. Every other contributor must receive at least one point. Do not assess yourself. Only relative weights matter.'
            first=module.QuestionBudget(question_name='assessments',question_text=context+'\n'+instruction,question_options=options,budget_sum=1000)
        return module.Survey([first,module.QuestionFreeText(question_name='valuation_reason',question_text=context+'\nYour answer was {{ '+first.question_name+'.answer }}. Explain your own assessment briefly.')])
    allocation=run['allocation']
    public={k:allocation[k] for k in ['bundles','shares','unallocated_share','settlement_payments','total_fare'] if k in allocation}
    context+=f"Your recorded inputs: {values[pid]}\nProposed outcome: {public}\n"
    if kind=='goods': context+='Your bundle value is the sum of your values for its items. There are no payments.\n'
    if kind=='chores': context+='Your burden is the sum of your costs for assigned chores. Lower burden is better; there are no payments.\n'
    if kind=='credit': context+='Shares are fractions of total credit. Any unallocated share stays unallocated.\n'
    if kind=='fare': context+='You PAY your listed settlement payment; this is not money you receive.\n'
    context+='Other participants’ private assessments are not shown. Do not assume their preferences match yours.\n'
    if history is not None: context+='Your own recorded history (fixture means authored example, not your statement): '+json.dumps(history)+'\nPast answers may contain mistakes; you may revise your judgment.\n'
    return module.Survey([
        module.QuestionLinearScale(question_name='fairness',question_text=context+'How fair does this proposal seem?',question_options=list(range(1,8)),option_labels={1:'Very unfair',7:'Very fair'}),
        module.QuestionMultipleChoice(question_name='acceptance',question_text=context+'Your fairness rating was {{ fairness.answer }}. Would you accept this proposal? Reject means ask for more discussion, with no guaranteed alternative.',question_options=['accept','reject','unsure']),
        module.QuestionFreeText(question_name='explanation',question_text=context+'Your decision was {{ acceptance.answer }} and rating {{ fairness.answer }}. Explain your judgment, separating your own outcome from concerns about the group.')])


def decode(spec,rows):
    values={}; kind=spec['type']
    for row in rows:
        pid=row['participant_id']; answers=row['answers']
        require(isinstance(answers.get('valuation_reason'),str) and answers['valuation_reason'].strip(),'Missing assessment rationale.')
        if kind=='fare':
            require(answers['input_confirmation']=='confirmed','Passenger requests corrected fare inputs. Create a corrected study before allocating.','input_revision_requested')
            values[pid]={'confirmed':True}
        elif kind=='chores':
            values[pid]={}
            for index,item in enumerate(spec['items']):
                answer=answers[f'cost_{index}']; require(answer in {'easy','difficult'},'Invalid chore difficulty.')
                values[pid][item['id']]=1 if answer=='easy' else spec['difficult_cost']
        elif kind=='credit' and 'assessments' not in answers:
            peers=[p['id'] for p in spec['participants'] if p['id']!=pid]
            values[pid]={p:answers[f'peer_{i}'] for i,p in enumerate(peers)}
            require(all(1<=number(v)<=1000 for v in values[pid].values()),'Peer weights must be between 1 and 1000.')
        else:
            keys=[p['id'] for p in spec['participants'] if p['id']!=pid] if kind=='credit' else [i['id'] for i in spec['items']]
            points=answers['assessments']
            if isinstance(points,dict):
                require(set(points)==set(keys),'Assessment keys changed.'); points=[points[k] for k in keys]
            require(isinstance(points,list) and len(points)==len(keys),'Expected one assessment per listed option.')
            nums=[number(v) for v in points]
            require(all(v==int(v) for v in nums) and sum(nums)==1000,'Assessments must total 1000 integer points.')
            values[pid]=dict(zip(keys,map(int,nums)))
    return validate_preferences(spec,values)


def report(store,output):
    spec=store.spec; run=store.current_run(); require(run is not None,'Solve current frozen inputs first.')
    snapshot=store.get('snapshots',run['snapshot_id']); allocation=run['allocation']
    checks=verify(spec,snapshot['values'],allocation); require(checks['passed'],'Allocation failed verification.','verification_failed')
    reaction=next((r for r in reversed(store.records('reactions')) if r['run_id']==run['id']),None)
    target=Path(output).resolve(); require(not target.exists(),'Use a new report directory.','already_exists'); target.mkdir(parents=True)
    write_json(target/'evidence.json',{'study':spec,'snapshot':snapshot,'run':run,'verification':checks,'reactions':reaction})
    esc=lambda v:html.escape(str(v))
    parts=["<!doctype html><html lang='en'><meta charset='utf-8'><title>Ariel allocation</title><style>body{font:17px system-ui;max-width:1000px;margin:3rem auto;padding:1rem}td,th{padding:.6rem;border-bottom:1px solid #ccc;text-align:left}pre{white-space:pre-wrap}</style>",f"<h1>{esc(spec.get('title',spec['type']))}</h1>",f"<p>Method: {esc(allocation['method'])}. Sources: {esc(snapshot['sources'])}. Fixtures are authored examples; simulations are not human evidence.</p>",'<table><tr><th>Participant</th><th>Outcome</th></tr>']
    for p in ids(spec):
        if 'bundles' in allocation:
            outcome=', '.join(allocation['bundles'][p]) or '(empty bundle)'
            amount=sum(snapshot['values'][p][i] for i in allocation['bundles'][p])
            outcome+=f" — {'cost' if spec['type']=='chores' else 'value'} {amount} under own inputs"
        elif 'shares' in allocation: outcome=f"Credit: {allocation['shares'][p]*100:.4f}% (exact fraction {allocation['exact_shares'][p]})"
        else: outcome=f"Pay {allocation['settlement_payments'][p]:.2f} {spec.get('currency','USD')} (exact {allocation['exact_payments'][p]})"
        parts.append(f'<tr><td>{esc(p)}</td><td>{esc(outcome)}</td></tr>')
    parts.append('</table>')
    if 'unallocated_share' in allocation: parts.append(f"<p>Unallocated credit: {allocation['unallocated_share']*100:.4f}% (exact {esc(allocation['exact_unallocated_share'])}). Display percentages are rounded independently.</p>")
    parts.append('<h2>Assumptions</h2><ul>'+''.join(f'<li>{esc(a)}</li>' for a in allocation['assumptions'])+'</ul>')
    for warning in allocation['warnings']: parts.append(f'<p>{esc(warning)}</p>')
    parts.append('<h2>Numerical checks</h2>')
    if spec['type'] in {'goods','chores'}:
        parts.append(f"<p>Envy-free: {checks['envy_free']}. Envy-free up to one item (EF1): {checks['ef1']}. Pareto efficient: {checks['pareto_optimal']}.</p>")
        parts.append('<p>EF1 means any envy disappears after removing at most one item from the envied bundle (goods) or from the envious person’s own bundle (chores). Pareto efficiency means no reassignment helps someone without hurting someone else under these inputs.</p>')
    elif spec['type']=='credit':
        parts.append(f"<p>All credit accounted for: {checks['accounted_for']}. Entire credit assigned: {checks['fully_allocated']}. Exact shares follow the stated impartial rule: {checks['formula_matches']}.</p>")
    else:
        parts.append(f"<p>Payments sum to the fare: {checks['budget_balanced']}. No passenger pays above their solo fare: {checks['individual_rationality']}. No group pays more than its own trip would cost: {checks['core']}.</p>")
        parts.append(f"<p>After cent rounding: total preserved {checks['settlement']['budget_balanced']}; solo-fare bounds {checks['settlement']['individual_rationality']}; group bounds {checks['settlement']['core']}.</p>")
    parts.append('<details><summary>Full verification evidence</summary><pre>'+esc(json.dumps(checks,indent=2))+'</pre></details><h2>Participant reactions</h2>')
    if reaction:
        for row in reaction['rows']:
            a=row['answers']; parts.append(f"<h3>{esc(row['participant_id'])} ({esc(row['source'])})</h3><p>Fairness {a['fairness']}/7; {esc(a['acceptance'])}.</p><p>{esc(a['explanation'])}</p>")
    else: parts.append('<p>No reactions collected yet.</p>')
    parts.append(f"<p>Organizer report: the evidence includes all submitted inputs. Subjective reactions are separate from numerical checks.</p><a href='evidence.json'>Evidence</a> · <a href='{esc(allocation['reference'])}'>Method reference</a></html>")
    path=target/'index.html'; path.write_text('\n'.join(parts))
    return store.add('reports',{'run_id':run['id'],'reactions_id':reaction['id'] if reaction else None,'path':str(path),'sha256':file_hash(path),'evidence_path':str(target/'evidence.json'),'evidence_sha256':file_hash(target/'evidence.json')})
