from pathlib import Path
import uuid

import pytest

edsl = pytest.importorskip("edsl")

from ariel.cli import allocate, freeze, next_action
from ariel.common import ArielError, write_json
from ariel.example import specification
from ariel.fielding import build, ingest
from ariel.report import build_report
from ariel.store import Store


def fixture_results(field, index, *, bad_identity=False, bad_survey=False, human_export=False):
    package = field["packages"][index]
    survey = edsl.Survey.git.load(package["paths"]["survey"])
    agents = edsl.AgentList.git.load(package["paths"]["agent_list"])
    agent = agents[0]
    if human_export:
        agent.name = str(uuid.uuid4())
        agent.traits["respondent_uuid"] = str(uuid.uuid4())
    if bad_identity:
        agent.traits["ariel_field_id"] = "wrong-round"
    if bad_survey:
        survey.questions[0].question_text += " An unauthorized alteration."
    answers = ({"room_values": [[5000, 3000, 2000], [3000, 5000, 2000], [3000, 2000, 5000]][index],
                "valuation_reason": f"Private rationale for {package['participant_id']}."} if field["stage"] == "preferences" else
               {"fairness": 5, "acceptance": "accept", "explanation": "Authored test reaction."})
    if field.get("instrument_version") in {"rent-reactions-v2", "rent-reactions-v3"}:
        answers.update(payment_direction="I pay the listed rent", net_benefit=400)
    if field.get("instrument_version") == "rent-reactions-v3":
        answers["preference_reflection"] = "I want to revise my room values"
    result = edsl.Result(agent=agent, scenario=edsl.Scenario({}), model=edsl.Model("test"), iteration=0,
                         answer=answers, survey=survey)
    results = edsl.Results(survey=survey, data=[result])
    target = Path(package["results_path"])
    results.git.save(str(target))
    return target


def test_native_round_trip_including_reactions_and_report(tmp_path):
    store = Store(tmp_path / "study")
    store.init(specification())
    field = build(store, tmp_path / "field", model="test")
    paths = [fixture_results(field, i) for i in range(3)]
    with pytest.raises(ArielError, match="Incomplete"):
        ingest(store, field["id"], paths[:2])
    assert not store.records("preferences")
    assert not (store.path / "evidence").exists()
    with pytest.raises(ArielError, match="Duplicate"):
        ingest(store, field["id"], paths + paths[:1])
    preferences = ingest(store, field["id"], paths)
    assert preferences["values"]["alice"]["garden"] == 1500
    assert set(preferences["sources"].values()) == {"fixture"}
    assert len(preferences["originals"]) == 3
    with pytest.raises(ArielError, match="already been"):
        ingest(store, field["id"], paths)
    freeze(store)
    allocate(store)
    reactions_field = build(store, tmp_path / "reactions", "reactions", "test")
    reactions = ingest(store, reactions_field["id"], [fixture_results(reactions_field, i) for i in range(3)])
    assert reactions["rows"][0]["answers"]["acceptance"] == "accept"
    assert reactions["rows"][0]["comprehension"]["payment_direction_correct"]
    # The expected surplus is 500; an incorrect answer is retained and flagged.
    assert not reactions["rows"][0]["comprehension"]["net_benefit_correct"]
    assert reactions["rows"][0]["revision_requested"]
    assert store.current_run()  # A revision request is not a submitted valuation revision.
    build_report(store, tmp_path / "report")
    assert next_action(store)["phase"] == "preference_review"


@pytest.mark.parametrize("bad", ["identity", "survey"])
def test_provenance_is_checked_before_any_write(tmp_path, bad):
    store = Store(tmp_path / "study")
    store.init(specification())
    field = build(store, tmp_path / "field", model="test")
    paths = [fixture_results(field, i, bad_identity=(i == 0 and bad == "identity"),
                             bad_survey=(i == 0 and bad == "survey")) for i in range(3)]
    with pytest.raises(ArielError):
        ingest(store, field["id"], paths)
    assert not store.records("preferences")


def test_human_and_mixed_packages_do_not_build_model_runs_for_humans(tmp_path):
    spec = specification()
    spec["participants"][0]["kind"] = "human"
    store = Store(tmp_path / "study")
    store.init(spec)
    field = build(store, tmp_path / "field", model="test")
    assert field["packages"][0]["run_command"] is None
    assert field["packages"][0]["human_handoff"]
    assert field["simulated_answers"] == 4


def test_old_reaction_round_cannot_attach_to_new_preferences(tmp_path):
    store = Store(tmp_path / "study")
    store.init(specification())
    field = build(store, tmp_path / "field", model="test")
    ingest(store, field["id"], [fixture_results(field, i) for i in range(3)])
    freeze(store)
    allocate(store)
    old = build(store, tmp_path / "old-reactions", "reactions", "test")
    newer = build(store, tmp_path / "new-preferences", model="test")
    ingest(store, newer["id"], [fixture_results(newer, i) for i in range(3)])
    with pytest.raises(ArielError, match="stale"):
        ingest(store, old["id"], [])


def test_humanize_transport_requires_matching_receipt(tmp_path):
    # Model the documented Humanize export format without contacting or impersonating a real respondent.
    spec = specification()
    spec["participants"][0]["kind"] = "human"
    store = Store(tmp_path / "study")
    store.init(spec)
    field = build(store, tmp_path / "field", model="test")
    paths = [fixture_results(field, i, human_export=(i == 0)) for i in range(3)]
    head = edsl.Results.git.load(str(paths[0])).git.log()[0]["commit"]
    receipt = tmp_path / "humanize-receipt.json"
    write_json(receipt, {"status": "ok", "data": {"human_survey_uuid": str(uuid.uuid4()),
               "object_type": "Results", "result_count": 1, "saved": {"commit": head, "path": str(paths[0])}}})
    record = ingest(store, field["id"], paths, [receipt])
    assert record["sources"] == {"alice": "human", "bob": "fixture", "claire": "fixture"}
    assert len(record["originals"]) == 4
    assert record["rows"][0]["human_survey_uuid"]


def test_test_model_is_never_human_without_receipt(tmp_path):
    spec = specification()
    spec["participants"][0]["kind"] = "human"
    store = Store(tmp_path / "study")
    store.init(spec)
    field = build(store, tmp_path / "field", model="test")
    paths = [fixture_results(field, i) for i in range(3)]
    record = ingest(store, field["id"], paths)
    assert set(record["sources"].values()) == {"fixture"}


def test_reaction_history_is_private_current_and_immutable(tmp_path):
    store = Store(tmp_path / "study")
    store.init(specification())
    prefs = build(store, tmp_path / "prefs", model="test")
    original = ingest(store, prefs['id'], [fixture_results(prefs, i) for i in range(3)])
    freeze(store)
    allocate(store)
    first = build(store, tmp_path / 'first', 'reactions', 'test')
    reactions = ingest(store, first['id'], [fixture_results(first, i) for i in range(3)])
    second = build(store, tmp_path / 'second', 'reactions', 'test')
    assert len(second['history_sources']) == 2
    for p in second['packages']:
        pid = p['participant_id']
        history = second['participant_histories'][pid]
        assert history[0]['record_id'] == original['id'] and history[1]['record_id'] == reactions['id']
        assert history[1]['answers']['net_benefit'] == 400  # Never silently fix old errors.
        for other in {'alice', 'bob', 'claire'} - {pid}:
            assert f'Private rationale for {other}' not in str(p['survey'])
        assert f'Private rationale for {pid}' in str(p['survey'])
        assert history[0]['source'] == 'fixture'
    newer = build(store, tmp_path / 'new-prefs', model='test')
    ingest(store, newer['id'], [fixture_results(newer, i) for i in range(3)])
    freeze(store)
    allocate(store)
    current = build(store, tmp_path / 'current', 'reactions', 'test')
    assert len(current['history_sources']) == 1
    assert all(len(h) == 1 for h in current['participant_histories'].values())


def test_reaction_history_checks_original_evidence_before_build(tmp_path):
    store = Store(tmp_path / 'study')
    store.init(specification())
    prefs = build(store, tmp_path / 'prefs', model='test')
    original = ingest(store, prefs['id'], [fixture_results(prefs, i) for i in range(3)])
    freeze(store)
    allocate(store)
    with open(original['originals'][0]['path'], 'ab') as stream:
        stream.write(b'changed')
    with pytest.raises(ArielError, match='history evidence changed'):
        build(store, tmp_path / 'reactions', 'reactions', 'test')
    assert not (tmp_path / 'reactions').exists()
