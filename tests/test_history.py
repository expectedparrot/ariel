import pytest

edsl = pytest.importorskip("edsl")
from ariel import benchmark, history
from ariel.common import ArielError, read_json


def save_answers(plan, path, answers):
    jobs = edsl.Jobs.git.load(plan["packages"][0]["jobs"])
    rows = [edsl.Result(agent=jobs.agents[0], scenario=scenario, model=jobs.models[0], iteration=0,
            answer=answers(scenario), survey=jobs.survey) for scenario in jobs.scenarios]
    edsl.Results(survey=jobs.survey, data=rows).git.save(str(path))


def test_history_uses_actual_answers_and_preserves_revisions(tmp_path):
    source = benchmark.build(tmp_path / "source", ["test"], repeats=1)
    plan = read_json(source["path"])
    cells = {c["id"]: c for c in plan["cells"]}
    # Deliberately wrong arithmetic and choice must be shown verbatim, without oracle corrections.
    def prior(s):
        return {**cells[s['cell_id']]['expected'], 'personal_choice': 'Unsure', 'net_a': 12345,
                'group_fairness': None, 'explanation': None}
    source_results = tmp_path / "original.ep"
    save_answers(plan, source_results, prior)
    built = history.build(source['path'], [source_results], tmp_path / 'history')
    new = read_json(built['path'])
    assert built['expected_interviews'] == 20
    assert built['expected_answers'] == 140
    for cell in new['cells']:
        context = cell['scenarios_by_model']['test']['context']
        assert ('12345' in context) == (cell['variant'] == 'with_history')
        assert 'all_correct' not in context and 'expected' not in context
        assert cell['prior_by_model']['test']['source'] == 'fixture'
        assert cell['prior_by_model']['test']['answers']['net_a'] == 12345
    by_id = {c['id']: c for c in new['cells']}
    def revised(s):
        return {**by_id[s['cell_id']]['expected'], 'group_fairness': 'Insufficient information',
                'reflection': 'I misunderstood earlier', 'explanation': 'I revised my earlier answer.'}
    result = tmp_path / 'new.ep'
    save_answers(new, result, revised)
    report = benchmark.ingest(built['path'], [result], tmp_path / 'report')
    evidence = read_json(report['evidence_path'])
    assert all(c['corrected'] == 10 for c in evidence['history_comparison'])
    assert evidence['rows'][0]['prior']['answers']['net_a'] == 12345
    assert 'reflection' in evidence['rows'][0]['answers']
    # History evidence is part of the immutable plan and checked on ingestion.
    with open(new['history_originals'][1]['path'], 'ab') as stream:
        stream.write(b'changed')
    with pytest.raises(ArielError, match='history evidence changed'):
        benchmark.load_plan(built['path'])


def test_comparison_counts_regression_instead_of_rewarding_consistency():
    def row(prior, current):
        return {'model': {'model': 'test'}, 'variant': 'with_history',
                'prior': {'checks': {'personal_choice': prior}},
                'checks': {'personal_choice': current}, 'answers': {'reflection': 'Fits my stated preferences'}}
    result = history.compare([row(True, False), row(False, False), row(False, True)])[0]
    assert result['corrected'] == 1 and result['regressed'] == 1 and result['persistently_incorrect'] == 1
