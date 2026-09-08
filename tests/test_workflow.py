import json
from pathlib import Path
import subprocess
import sys

import pytest

from ariel.cli import allocate, freeze, import_preferences, main, next_action
from ariel.common import ArielError, write_json
from ariel.example import specification, valuations
from ariel.report import build_report
from ariel.store import Store


def setup_project(tmp_path):
    store = Store(tmp_path / "study")
    store.init(specification())
    inputs = tmp_path / "values.json"
    write_json(inputs, valuations())
    import_preferences(store, inputs, "fixture")
    return store, inputs


def test_round_trip_and_new_preferences_invalidate_derived_results(tmp_path):
    store, inputs = setup_project(tmp_path)
    assert next_action(store)["phase"] == "freeze"
    freeze(store)
    run = allocate(store)
    report = build_report(store, tmp_path / "report")
    assert Path(report["path"]).is_file()
    assert "fixture" in Path(report["path"]).read_text()
    assert next_action(store)["phase"] == "reactions"
    assert allocate(store)["id"] == run["id"]
    import_preferences(store, inputs, "fixture")
    assert store.current_run() is None
    assert len(store.records("runs")) == 1
    with pytest.raises(ArielError):
        allocate(store)


def test_tampered_state_and_report_detected(tmp_path):
    store, _ = setup_project(tmp_path)
    freeze(store)
    allocate(store)
    report = build_report(store, tmp_path / "report")
    Path(report["path"]).write_text("changed")
    with pytest.raises(ArielError, match="modified"):
        next_action(store)
    path = store.path / "study.json"
    data = json.loads(path.read_text())
    data["spec"]["total_rent"] = 4000
    path.write_text(json.dumps(data))
    with pytest.raises(ArielError, match="changed"):
        store.spec


def test_simulated_participants_cannot_be_relabelled_human(tmp_path):
    store, inputs = setup_project(tmp_path)
    with pytest.raises(ArielError, match="Human imports"):
        import_preferences(store, inputs, "human")


def test_cli_envelopes_and_exit_status(tmp_path, capsys):
    assert main(["demo", str(tmp_path / "demo")]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["data"]["model_calls"] == 0
    assert result["status"] == "ok"
    process = subprocess.run([sys.executable, "-m", "ariel", "unknown"], capture_output=True, text=True)
    assert process.returncode == 2
    assert json.loads(process.stdout)["errors"][0]["code"] == "usage_error"
    assert process.stderr == ""


def test_report_escapes_user_content(tmp_path):
    store = Store(tmp_path / "study")
    spec = specification()
    spec["title"] = "<script>alert(1)</script>"
    store.init(spec)
    inputs = tmp_path / "inputs.json"
    write_json(inputs, valuations())
    import_preferences(store, inputs, "fixture")
    freeze(store)
    allocate(store)
    report = build_report(store, tmp_path / "report")
    assert "<script>" not in Path(report["path"]).read_text()
