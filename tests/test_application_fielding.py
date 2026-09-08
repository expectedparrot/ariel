from pathlib import Path
import pytest
edsl=pytest.importorskip('edsl')
from ariel.applications import example
from ariel.fielding import build,ingest
from ariel.cli import freeze,allocate,next_action
from ariel.store import Store
from ariel.report import build_report
from ariel.common import ArielError


def responses(field,spec):
    paths=[]
    for package in field['packages']:
        survey=edsl.Survey.git.load(package['paths']['survey']); agents=edsl.AgentList.git.load(package['paths']['agent_list'])
        if field['stage']=='reactions': answers={'fairness':4,'acceptance':'reject','explanation':'Authored disagreement, not LLM evidence.'}
        else:
            answers={'valuation_reason':'Authored assessment.'}
            if spec['type']=='chores': answers.update({f'cost_{i}':'easy' for i in range(len(spec['items']))})
            elif spec['type']=='credit': answers.update({f'peer_{i}':10*(i+1) for i in range(len(spec['participants'])-1)})
            elif spec['type']=='fare': answers['input_confirmation']='confirmed'
            else:
                n=len(survey.questions[0].question_options); points=[1000//n]*n; points[-1]+=1000-sum(points); answers['assessments']=points
        result=edsl.Result(agent=agents[0],scenario=edsl.Scenario({}),model=edsl.Model('test'),iteration=0,answer=answers,survey=survey)
        path=Path(package['results_path']); edsl.Results(survey=survey,data=[result]).git.save(str(path)); paths.append(path)
    return paths


@pytest.mark.parametrize('kind',['goods','chores','credit','fare'])
def test_native_edsl_full_workflow(kind,tmp_path):
    spec,_=example(kind); store=Store(tmp_path/'study'); store.init(spec)
    field=build(store,tmp_path/'prefs',model='test'); paths=responses(field,spec)
    with pytest.raises(ArielError): ingest(store,field['id'],paths[:-1])
    assert not store.records('preferences')
    record=ingest(store,field['id'],paths); assert set(record['sources'].values())=={'fixture'}
    freeze(store); run=allocate(store); assert run['allocation']['verification']['passed']
    reaction=build(store,tmp_path/'reaction','reactions','test')
    result=ingest(store,reaction['id'],responses(reaction,spec))
    assert result['rows'][0]['answers']['acceptance']=='reject'
    build_report(store,tmp_path/'report'); assert next_action(store)['phase']=='complete'
    # New submissions invalidate derived allocations for every application.
    newer=build(store,tmp_path/'new-prefs',model='test')
    ingest(store,newer['id'],responses(newer,spec)); assert store.current_run() is None
    with pytest.raises(ArielError,match='stale'): ingest(store,reaction['id'],[])
