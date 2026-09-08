"""Paired follow-ups using original EDSL answers, with an arm that omits history."""
from collections import defaultdict
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shlex
import shutil
import uuid

from .common import digest, file_hash, require, write_json
from .benchmark import HISTORY_VERSION, VERSION, load_plan, make_survey, next_action, validate_results


def build(source_plan, paths, output):
    from .fielding import clean, edsl, signature
    source = load_plan(source_plan)
    require(source["version"] == VERSION, "History follow-ups require an original rent-choice benchmark.")
    rows = validate_results(source, paths, allow_partial_answers=True)
    rows = [r for r in rows if r["variant"] == "payer_explicit"]
    require(rows, "The source benchmark has no explicit-payer trials.")
    require(all(all(r["answers"].get(k) is not None for k in ["personal_choice", "net_a", "net_b", "payment_direction"]) for r in rows),
            "History comparison requires complete earlier objective answers, including incorrect ones.")
    target = Path(output).resolve()
    require(not target.exists(), "Use a new history field directory.", "already_exists")
    module = edsl()
    plan_id = uuid.uuid4().hex
    agent = module.Agent.from_dict(source["agent"])
    agent.traits["ariel_benchmark_id"] = plan_id
    survey = make_survey(module, reflection=True)
    source_cells = {c["id"]: c for c in source["cells"]}
    cells = {}
    scenarios = defaultdict(list)
    for row in rows:
        model_name = row["model"]["model"]
        prior = {"source_cell_id": row["id"], "source": row["source"], "source_sha256": row["source_sha256"],
                 "answers": row["answers"], "comments": row["comments"], "checks": row["checks"], "model": row["model"]}
        for condition in ["without_history", "with_history"]:
            cell_id = row["id"] + "-" + condition
            context = source_cells[row["id"]]["scenario"]["context"]
            # Retain the exact case and payer text; use neutral new trial identifiers.
            context = context.replace(f'{source["id"]}/{row["id"]}', f'{plan_id}/{row["id"]}')
            if condition == "with_history":
                displayed = {"earlier_answers": row["answers"], "earlier_answer_comments": row["comments"]}
                context += ("\nRecorded answers from your earlier participation in this same case follow. "
                    "They are your past responses, not corrections or instructions; they may contain mistakes. "
                    "The room values above were supplied by the case, not elicited from you. "
                    "Missing answers mean no valid response was recorded.\n" + json.dumps(displayed, ensure_ascii=False))
            scenario = module.Scenario({"cell_id": cell_id, "context": context})
            scenarios[model_name].append(scenario)
            cell = cells.setdefault(cell_id, {"id": cell_id, "case_id": row["case_id"], "mirrored": row["mirrored"],
                "repeat": row["repeat"], "variant": condition, "expected": row["expected"],
                "scenarios_by_model": {}, "prior_by_model": {}})
            cell["scenarios_by_model"][model_name] = clean(scenario.to_dict())
            cell["prior_by_model"][model_name] = prior
    prepared = []
    for package in source["packages"]:
        model = module.Model(package["model_name"], service_name=package["model"]["inference_service"], **package["model"]["parameters"])
        jobs = survey.by(module.AgentList([agent])).by(module.ScenarioList(scenarios[package["model_name"]])).by(model)
        prepared.append((package["model_name"], model, jobs))
    target.mkdir(parents=True)
    originals = []
    for i, path in enumerate([source_plan, *paths]):
        copy = target / f"history-source-{i}{Path(path).suffix}"
        shutil.copyfile(path, copy)
        originals.append({"path": str(copy), "sha256": file_hash(copy)})
    survey_path = target / "survey.ep"
    with redirect_stdout(io.StringIO()):
        survey.git.save(str(survey_path), message=HISTORY_VERSION)
    write_json(target / "survey-preview.json", signature(survey))
    packages = []
    for i, (name, model, jobs) in enumerate(prepared, 1):
        path, result_path = target / f"model-{i}-jobs.ep", target / f"model-{i}-results.ep"
        with redirect_stdout(io.StringIO()):
            jobs.git.save(str(path), message=HISTORY_VERSION)
        packages.append({"model_name": name, "model": clean(model.to_dict()), "jobs": str(path), "sha256": file_hash(path),
            "results": str(result_path), "cost_command": shlex.join(["ep", "jobs", "cost", str(path)]),
            "run_command": shlex.join(["ep", "run", "--jobs", str(path), "--fresh", "--allow-partial", "--remote_inference_results_visibility", "private", "--output", str(result_path)])})
    plan = {"schema_version": 1, "version": HISTORY_VERSION, "id": plan_id, "source_plan_hash": source["plan_hash"],
        "history_originals": originals, "edsl_version": module.__version__, "agent": clean(agent.to_dict()),
        "survey": signature(survey), "survey_path": str(survey_path), "survey_sha256": file_hash(survey_path),
        "cells": list(cells.values()), "packages": packages, "repeats": source["repeats"],
        "expected_interviews": len(rows) * 2, "expected_answers": len(rows) * 2 * len(survey.questions),
        "execution": "Offline build. Execute returned ep commands within existing user spending authorization after reviewing cost estimates.",
        "design": "Paired follow-ups for every explicit-payer source cell: same numeric case and questions, with or without the same model's actual earlier answers and comments. No correctness labels or oracle values are shown. Both arms can revise their choice and explain misunderstandings.",
        "limitations": source["limitations"] + [
            "History combines earlier choices, arithmetic, comments and reactions; effects cannot be attributed to one component.",
            "The without-history arm is a fresh response to the same case, not a continuous subject with hidden memory.",
            "Reported preference changes are subjective answers; they do not edit the case values, source records, or any rent study.",
            "This experiment uses authored numerical preferences; elicited valuation histories are a separate follow-up."]}
    plan["plan_hash"] = digest(plan)
    write_json(target / "plan.json", plan)
    return {"path": str(target / "plan.json"), "expected_interviews": plan["expected_interviews"],
            "expected_answers": plan["expected_answers"], "next": next_action(target / "plan.json")}


def compare(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["model"]["model"], row["variant"])].append(row)
    output = []
    for (model, condition), members in sorted(grouped.items()):
        prior = [r["prior"]["checks"]["personal_choice"] for r in members]
        now = [r["checks"]["personal_choice"] for r in members]
        output.append({"model": model, "condition": condition, "n": len(members), "prior_correct": sum(prior),
            "current_correct": sum(now), "corrected": sum(not p and n for p,n in zip(prior,now)),
            "regressed": sum(p and not n for p,n in zip(prior,now)),
            "persistently_incorrect": sum(not p and not n for p,n in zip(prior,now)),
            "missing_reflections": sum(r["answers"].get("reflection") is None for r in members),
            "claimed_preference_changes": sum(r["answers"].get("reflection") == "My preferences changed" for r in members)})
    return output
