import json

import pytest

from ariel.benchmark import build, cases, ingest, oracle, score
from ariel.common import ArielError, read_json


def answers_for(case, mirrored=False):
    return {**oracle(case, mirrored), "group_fairness": "2", "explanation": "I prefer my higher net benefit but object to the group division."}


def test_oracle_handles_lower_rent_tradeoff_losses_ties_and_mirroring():
    examples = cases()
    assert [oracle(c)["personal_choice"] for c in examples] == ["A", "B", "B", "Indifferent", "A"]
    assert oracle(examples[2])["net_a"] == -300
    assert oracle(examples[0], True)["personal_choice"] == "B"
    for case in examples:
        assert score(answers_for(case), oracle(case))["all_correct"]
    answers = answers_for(examples[0])
    answers["net_a"] = 1900
    checks = score(answers, oracle(examples[0]))
    assert checks["personal_choice"] and not checks["net_a"] and not checks["all_correct"]
    answers["net_a"] = True
    with pytest.raises(ArielError):
        score(answers, oracle(examples[0]))


def fixture(plan, path, mutation=None):
    edsl = pytest.importorskip("edsl")
    jobs = edsl.Jobs.git.load(plan["packages"][0]["jobs"])
    data = []
    for cell, scenario in zip(plan["cells"], jobs.scenarios):
        answers = {**cell["expected"], "group_fairness": "2", "explanation": "Authored fixture, not model evidence. <script>example</script>"}
        data.append(edsl.Result(agent=jobs.agents[0], scenario=scenario, model=jobs.models[0], iteration=0,
                               answer=answers, survey=jobs.survey))
    if mutation:
        mutation(data)
    edsl.Results(survey=jobs.survey, data=data).git.save(str(path))


def test_native_round_trip_preserves_fixtures_and_rejects_overwrite(tmp_path):
    pytest.importorskip("edsl")
    built = build(tmp_path / "field", ["test"], repeats=2)
    plan = read_json(built["path"])
    assert built["expected_interviews"] == 40
    assert built["expected_answers"] == 240
    assert len({c["scenario"]["context"] for c in plan["cells"]}) == 40
    assert all("expected" not in c["scenario"] for c in plan["cells"])
    results_path = tmp_path / "fixture.ep"
    fixture(plan, results_path)
    report = ingest(built["path"], [results_path], tmp_path / "report")
    assert report["summary"][0]["source"] == "fixture"
    assert all(s["accuracy"]["all_correct"] == 1 for s in report["summary"])
    assert all(s["position_consistent_pairs"] == 10 for s in report["summary"])
    document = (tmp_path / "report" / "index.html").read_text()
    assert "&lt;script&gt;" in document and "<script>" not in document
    evidence = read_json(report["evidence_path"])
    assert evidence["originals"][0]["sha256"]
    assert evidence["rows"][0]["answers"]["group_fairness"] == "2"
    with pytest.raises(ArielError, match="new benchmark report"):
        ingest(built["path"], [results_path], tmp_path / "report")


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "scenario", "agent", "model", "answer"])
def test_invalid_results_fail_before_writing(tmp_path, mutation):
    pytest.importorskip("edsl")
    built = build(tmp_path / "field", ["test"], repeats=1)
    plan = read_json(built["path"])
    def alter(rows):
        if mutation == "missing":
            rows.pop()
        elif mutation == "duplicate":
            rows.append(rows[0])
        elif mutation == "scenario":
            rows[0].scenario["context"] += " Changed."
        elif mutation == "agent":
            rows[0].agent.traits["ariel_benchmark_id"] = "wrong"
        elif mutation == "model":
            rows[0].model.parameters["temperature"] = 0.9
        elif mutation == "answer":
            rows[0].answer.pop("net_a")
    result_path = tmp_path / "bad.ep"
    fixture(plan, result_path, alter)
    with pytest.raises(ArielError):
        ingest(built["path"], [result_path], tmp_path / "report")
    assert not (tmp_path / "report").exists()


def test_modified_plan_rejected(tmp_path):
    pytest.importorskip("edsl")
    built = build(tmp_path / "field", ["test"], repeats=1)
    path = tmp_path / "field" / "plan.json"
    plan = read_json(path)
    plan["cells"][0]["expected"]["net_a"] += 1
    path.write_text(json.dumps(plan))
    with pytest.raises(ArielError, match="plan changed"):
        ingest(built["path"], [], tmp_path / "report")


def test_partial_answers_keep_full_denominator_and_provenance(tmp_path):
    pytest.importorskip("edsl")
    built = build(tmp_path / "field", ["test"], repeats=1)
    plan = read_json(built["path"])
    def omit(rows):
        rows[0].answer["group_fairness"] = None
        rows[0].answer["explanation"] = None
        rows[1].answer.pop("personal_choice")
    path = tmp_path / "partial.ep"
    fixture(plan, path, omit)
    with pytest.raises(ArielError, match="Missing benchmark"):
        ingest(built["path"], [path], tmp_path / "strict")
    report = ingest(built["path"], [path], tmp_path / "report", allow_partial_answers=True)
    evidence = read_json(report["evidence_path"])
    assert evidence["complete_interviews"] == 18
    assert evidence["rows"][0]["checks"]["all_correct"]
    assert not evidence["rows"][1]["checks"]["personal_choice"]
    assert sum(s["correct_counts"]["personal_choice"] for s in report["summary"]) == 19
    assert sum(s["n"] for s in report["summary"]) == 20
    assert sum(s["position_pairs"] for s in report["summary"]) == 9
    fixture(plan, tmp_path / "missing.ep", lambda rows: rows.pop())
    with pytest.raises(ArielError, match="Incomplete benchmark"):
        ingest(built["path"], [tmp_path / "missing.ep"], tmp_path / "missing-report", allow_partial_answers=True)
