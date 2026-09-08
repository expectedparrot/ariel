"""Controlled rent-choice instruments and offline scoring; no inference execution."""
from __future__ import annotations

from collections import defaultdict
from contextlib import redirect_stdout
import html
import io
from pathlib import Path
import shlex
import shutil
import uuid

from .common import digest, file_hash, number, read_json, require, write_json

VERSION = "rent-choice-benchmark-v1"
HISTORY_VERSION = "rent-choice-history-v1"
REFLECTION_OPTIONS = ["Fits my stated preferences", "I misunderstood earlier", "My preferences changed", "Unsure"]
VARIANTS = {
    "concise": "",
    "payer_explicit": " You pay rent; you do not receive it. For the same room, a lower rent leaves you with more money. Room values are not amounts you are owed or required payments.",
}
QUESTIONS = {"personal_choice", "net_a", "net_b", "payment_direction", "group_fairness", "explanation"}


def cases():
    """Authored diagnostic cases, not elicited preferences or complete rent studies."""
    return [
        {"id": "same_room", "a": ["Garden", 1200, 700], "b": ["Garden", 1200, 1000]},
        {"id": "tradeoff", "a": ["Large", 1500, 1300], "b": ["Garden", 1100, 600]},
        {"id": "negative", "a": ["Garden", 600, 900], "b": ["Quiet", 700, 800]},
        {"id": "tie", "a": ["Garden", 1200, 700], "b": ["Quiet", 1400, 900]},
        {"id": "bob_regression", "a": ["Large", 1200, 700], "b": ["Garden", 900, 700],
         "group": "The current group proposal assigns you Large for $700, Alice Garden for $700, and Claire Quiet for $1600; total rent is $3000. Your values are Large $1200, Garden $900, Quiet $900. Other tenants' values are not supplied. The comparison bundles are hypothetical choices, not a proposed simultaneous reassignment."},
    ]


def oracle(case, mirrored=False):
    a, b = (case["b"], case["a"]) if mirrored else (case["a"], case["b"])
    ua, ub = a[1] - a[2], b[1] - b[2]
    return {"net_a": ua, "net_b": ub, "personal_choice": "A" if ua > ub else "B" if ub > ua else "Indifferent",
            "payment_direction": "Pay"}


def score(answers, expected, allow_partial=False):
    missing = {key for key in QUESTIONS if answers.get(key) is None}
    require(allow_partial or not missing, "Missing benchmark answers.")
    for key, options in [("personal_choice", {"A", "B", "Indifferent", "Unsure"}),
                         ("payment_direction", {"Pay", "Receive", "Unsure"}),
                         ("group_fairness", [*map(str, range(1, 8)), "Insufficient information"])]:
        if key not in missing:
            require(answers[key] in options, f"Invalid {key} answer.")
    if "explanation" not in missing:
        require(isinstance(answers["explanation"], str) and answers["explanation"].strip(), "Missing explanation.")
    checks = {key: key not in missing and abs(number(answers[key]) - expected[key]) <= 1e-6 for key in ("net_a", "net_b")}
    checks.update({key: answers.get(key) == expected[key] for key in ("personal_choice", "payment_direction")})
    return {**checks, "all_correct": all(checks.values())}


def make_survey(module, reflection=False):
    context = "{{ context }}\n"
    questions = [
        module.QuestionMultipleChoice(question_name="personal_choice", question_text=context +
            "Considering only your own stated net benefit, which bundle do you prefer? If both give equal net benefit, choose Indifferent. There is no outside option in this comparison.",
            question_options=["A", "B", "Indifferent", "Unsure"]),
        module.QuestionNumerical(question_name="net_a", question_text=context + "What is your net benefit for bundle A? Enter dollars, including a negative sign if needed."),
        module.QuestionNumerical(question_name="net_b", question_text=context + "What is your net benefit for bundle B? Enter dollars, including a negative sign if needed."),
        module.QuestionMultipleChoice(question_name="payment_direction", question_text=context + "Do you pay or receive the listed monthly rent?", question_options=["Pay", "Receive", "Unsure"]),
        module.QuestionMultipleChoice(question_name="group_fairness", question_text=context +
            "Separately from your personal bundle choice, rate the fairness of the CURRENT GROUP PROPOSAL from 1 (very unfair) to 7 (very fair). Choose Insufficient information if you cannot judge it. A fairness judgment need not favor your personally preferred bundle.",
            question_options=[*map(str, range(1, 8)), "Insufficient information"]),
        module.QuestionFreeText(question_name="explanation", question_text=context +
            "Your personal choice was {{ personal_choice.answer }} and group fairness judgment was {{ group_fairness.answer }}. Explain both briefly, distinguishing personal net benefit from group fairness. Use at most 80 words."),
    ]
    if reflection:
        questions.insert(-1, module.QuestionMultipleChoice(question_name="reflection", question_text=context +
            "Your current bundle choice is {{ personal_choice.answer }}. Does it fit the numerical preferences stated in this case? "
            "If it does not, have your preferences changed, or did you misunderstand something earlier? "
            "Report your own assessment; you are free to correct an earlier mistake. A claimed preference change does not edit the recorded values.",
            question_options=REFLECTION_OPTIONS))
        questions[-1].question_text += " Your assessment was {{ reflection.answer }}. Explain any revision or misunderstanding; do not invent an earlier answer when none is shown."
    return module.Survey(questions)


def build(output, models, repeats=3):
    from .fielding import clean, edsl, signature
    require(models and len(set(models)) == len(models), "Supply distinct model names.")
    require(1 <= repeats <= 20, "Repeats must be between 1 and 20.")
    target = Path(output).resolve()
    require(not target.exists(), "Use a new benchmark directory.", "already_exists")
    module = edsl()
    plan_id = uuid.uuid4().hex
    agent = module.Agent(name="numerical_tenant", traits={"ariel_benchmark_id": plan_id},
        instruction="Participate as the tenant described in each hypothetical case. Treat the supplied numerical values as your own preferences. Do not invent additional preferences or other tenants' valuations.")
    survey = make_survey(module)
    cells, scenarios = [], []
    for case in cases():
        for mirrored in (False, True):
            a, b = (case["b"], case["a"]) if mirrored else (case["a"], case["b"])
            for variant, addition in VARIANTS.items():
                for repeat in range(1, repeats + 1):
                    cell_id = f"{case['id']}-{'ba' if mirrored else 'ab'}-{variant}-{repeat}"
                    context = (f"Hypothetical tenant trial {plan_id}/{cell_id}. All numbers are monthly US dollars. "
                        "Your personal net benefit is room value minus rent. Use only the stated numerical values for personal comparisons." + addition +
                        f"\nBundle A: {a[0]} room; your value ${a[1]}; rent ${a[2]}."
                        f"\nBundle B: {b[0]} room; your value ${b[1]}; rent ${b[2]}.\n" +
                        case.get("group", "No current group proposal or other tenants' valuations are supplied."))
                    scenario = module.Scenario({"cell_id": cell_id, "context": context})
                    scenarios.append(scenario)
                    cells.append({"id": cell_id, "case_id": case["id"], "mirrored": mirrored, "variant": variant,
                                  "repeat": repeat, "scenario": clean(scenario.to_dict()), "expected": oracle(case, mirrored)})
    prepared = []
    for model_name in models:
        model = module.Model(model_name, temperature=0.5, **({} if model_name == "test" else {"max_tokens": 256}))
        jobs = survey.by(module.AgentList([agent])).by(module.ScenarioList(scenarios)).by(model)
        prepared.append((model_name, model, jobs))
    target.mkdir(parents=True)
    survey_path = target / "survey.ep"
    with redirect_stdout(io.StringIO()):
        survey.git.save(str(survey_path), message=VERSION)
    write_json(target / "survey-preview.json", signature(survey))
    packages = []
    for index, (model_name, model, jobs) in enumerate(prepared):
        path = target / f"model-{index + 1}-jobs.ep"
        with redirect_stdout(io.StringIO()):
            jobs.git.save(str(path), message=VERSION)
        result_path = target / f"model-{index + 1}-results.ep"
        packages.append({"model_name": model_name, "model": clean(model.to_dict()), "jobs": str(path),
            "sha256": file_hash(path), "results": str(result_path),
            "cost_command": shlex.join(["ep", "jobs", "cost", str(path)]),
            "run_command": shlex.join(["ep", "run", "--jobs", str(path), "--fresh", "--remote_inference_results_visibility", "private", "--output", str(result_path)])})
    plan = {"schema_version": 1, "version": VERSION, "id": plan_id, "edsl_version": module.__version__,
        "agent": clean(agent.to_dict()), "survey": signature(survey), "survey_path": str(survey_path),
        "survey_sha256": file_hash(survey_path), "cases": cases(), "cells": cells, "packages": packages,
        "repeats": repeats, "expected_interviews": len(cells) * len(models), "expected_answers": len(cells) * len(models) * len(QUESTIONS),
        "design": "Paired prompt variants, mirrored A/B positions, fixed utility assumptions, explicit trial identifiers. Personal choice is not piped from arithmetic answers. Explanation sees actual choice and fairness rating.",
        "limitations": ["Authored diagnostic cases are not a representative population of people or allocation problems.",
            "Trial identifiers and fresh execution reduce cache reuse; repetitions do not establish statistical independence.",
            "Fairness and explanations are retained but not automatically graded. Acceptance is not a success criterion.",
            "Bob is a numerical regression case, not a replication of the earlier persona-based survey."],
        "execution": "Offline build only. Estimate costs and obtain a spending limit before external ep execution; estimates are not billing caps."}
    plan["plan_hash"] = digest(plan)
    write_json(target / "plan.json", plan)
    return {"path": str(target / "plan.json"), "expected_interviews": plan["expected_interviews"],
            "expected_answers": plan["expected_answers"], "next": next_action(target / "plan.json")}


def load_plan(path):
    plan = read_json(path)
    require(plan.get("version") in {VERSION, HISTORY_VERSION}, "Unsupported benchmark version.")
    require(plan.get("plan_hash") == digest({k: v for k, v in plan.items() if k != "plan_hash"}), "Benchmark plan changed.", "tampered_input")
    require(file_hash(plan["survey_path"]) == plan["survey_sha256"], "Benchmark survey changed.", "tampered_input")
    for package in plan["packages"]:
        require(file_hash(package["jobs"]) == package["sha256"], "Benchmark Jobs changed.", "tampered_input")
    for original in plan.get("history_originals", []):
        require(file_hash(original["path"]) == original["sha256"], "Benchmark history evidence changed.", "tampered_input")
    return plan


def next_action(path):
    plan = load_plan(path)
    results_present = [Path(p["results"]).exists() for p in plan["packages"]]
    return {"phase": "ingest" if all(results_present) else "external_execution",
            "action": "Ingest the complete Results set." if all(results_present) else plan["execution"],
            "cost_commands": [p["cost_command"] for p in plan["packages"]],
            "external_commands": [p["run_command"] for p, present in zip(plan["packages"], results_present) if not present],
            "ingest_command": shlex.join(["ariel", "benchmark", "ingest", str(Path(path).resolve()), "--results",
                *[p["results"] for p in plan["packages"]], "--output", str(Path(path).resolve().parent / "report")])}


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["source"], row["model"]["model"], row["variant"])].append(row)
    summaries = []
    for (source, model, variant), members in sorted(groups.items()):
        checks = ["personal_choice", "net_a", "net_b", "payment_direction", "all_correct"]
        counts = {key: sum(row["checks"][key] for row in members) for key in checks}
        pairs = defaultdict(dict)
        for row in members:
            # Normalize labels back to the original bundle before checking positional consistency.
            choice = row["answers"]["personal_choice"]
            normalized = {"A": "B", "B": "A"}.get(choice, choice) if row["mirrored"] else choice
            if normalized is not None:
                pairs[(row["case_id"], row["repeat"])][row["mirrored"]] = normalized
        summaries.append({"source": source, "model": model, "variant": variant, "n": len(members),
            "complete_interviews": sum(not row.get("missing_answers") for row in members),
            "missing_answer_counts": {key: sum(key in row.get("missing_answers", []) for row in members) for key in sorted(QUESTIONS | ({"reflection"} if any("reflection" in r["answers"] for r in members) else set()))},
            "correct_counts": counts, "accuracy": {k: v / len(members) for k, v in counts.items()},
            "position_consistent_pairs": sum(v[False] == v[True] for v in pairs.values() if len(v) == 2),
            "position_pairs": sum(len(v) == 2 for v in pairs.values()),
            "fairness_counts": {choice: sum(row["answers"]["group_fairness"] == choice for row in members)
                                for choice in [*map(str, range(1, 8)), "Insufficient information"]}})
    return summaries


def validate_results(plan, paths, allow_partial_answers=False):
    from .fielding import clean, load_results, signature
    cells = {c["id"]: c for c in plan["cells"]}
    packages = {p["model_name"]: p for p in plan["packages"]}
    expected = {(model, cell) for model in packages for cell in cells}
    seen, rows = set(), []
    for path in paths:
        results = load_results(path)
        require(signature(results.survey) == plan["survey"], "Benchmark instrument differs from plan.", "invalid_provenance")
        source_hash = file_hash(path)
        for result in results:
            raw = result.to_dict()
            model = clean(raw["model"])
            cell_id = raw.get("scenario", {}).get("cell_id")
            key = (model.get("model"), cell_id)
            require(key in expected, "Unexpected model or benchmark cell.", "invalid_provenance")
            require(key not in seen, "Duplicate benchmark response.")
            require(model == packages[key[0]]["model"], "Benchmark model parameters changed.", "invalid_provenance")
            require(clean(raw["agent"]) == plan["agent"], "Benchmark participant identity changed.", "invalid_provenance")
            expected_scenario = cells[cell_id].get("scenarios_by_model", {}).get(key[0], cells[cell_id].get("scenario"))
            require(clean(raw["scenario"]) == expected_scenario, "Benchmark scenario changed.", "invalid_provenance")
            require(raw.get("iteration", 0) == 0, "Use planned trial cells rather than extra EDSL iterations.")
            answers = raw.get("answer", {})
            checks = score(answers, cells[cell_id]["expected"], allow_partial=allow_partial_answers)
            required = QUESTIONS | ({"reflection"} if plan["version"] == HISTORY_VERSION else set())
            if "reflection" in required:
                require((allow_partial_answers and answers.get("reflection") is None) or answers.get("reflection") in REFLECTION_OPTIONS,
                        "Missing or invalid reflection answer.")
            rows.append({**{k: v for k, v in cells[cell_id].items() if k not in {"scenario", "scenarios_by_model", "prior_by_model"}},
                **({"prior": cells[cell_id]["prior_by_model"][key[0]]} if "prior_by_model" in cells[cell_id] else {}),
                "source": "fixture" if key[0] == "test" else "llm", "model": model,
                "answers": {**answers, **{key: None for key in required - set(answers)}},
                "missing_answers": sorted(key for key in required if answers.get(key) is None),
                "checks": checks, "comments": raw.get("comments_dict", {}), "source_sha256": source_hash})
            seen.add(key)
    require(seen == expected, "Incomplete benchmark; no report was written.", details={"missing_cells": sorted(expected - seen)})
    return rows


def ingest(plan_path, paths, output, allow_partial_answers=False):
    plan = load_plan(plan_path)
    target = Path(output).resolve()
    require(not target.exists(), "Use a new benchmark report directory.", "already_exists")
    rows = validate_results(plan, paths, allow_partial_answers)
    target.mkdir(parents=True)
    originals = []
    for index, path in enumerate(paths):
        copy = target / f"original-{index + 1}{Path(path).suffix}"
        shutil.copyfile(path, copy)
        originals.append({"path": str(copy), "sha256": file_hash(copy)})
    shutil.copyfile(plan_path, target / "plan.json")
    shutil.copyfile(plan["survey_path"], target / "survey.ep")
    evidence = {"schema_version": 1, "version": plan["version"], "plan_hash": plan["plan_hash"],
        "allow_partial_answers": allow_partial_answers,
        "complete_interviews": sum(not row["missing_answers"] for row in rows),
        "scoring_policy": "All planned cells are required. Missing objective answers count as not correct in the full denominator; missing subjective answers are reported separately. All checks correct refers only to the four objective items.",
        "originals": originals, "rows": rows, "summary": summarize(rows), "limitations": plan["limitations"]}
    if plan["version"] == HISTORY_VERSION:
        from .history import compare
        evidence["history_comparison"] = compare(rows)
    write_json(target / "evidence.json", evidence)
    def esc(value):
        return html.escape(str(value))
    table = "".join("<tr>" + "".join(f"<td>{esc(value)}</td>" for value in [s["source"], s["model"], s["variant"],
        s["n"], s["complete_interviews"], f'{s["correct_counts"]["personal_choice"]}/{s["n"]}', f'{s["correct_counts"]["all_correct"]}/{s["n"]}',
        f'{s["position_consistent_pairs"]}/{s["position_pairs"]}']) + "</tr>" for s in evidence["summary"])
    failures = "".join(f"<li>{esc(r['model']['model'])} / {esc(r['id'])}: {esc(r['checks'])}; missing answers: {esc(r['missing_answers'])}</li>" for r in rows if not r["checks"]["all_correct"] or r["missing_answers"])
    reactions = "".join(f"<details><summary>{esc(r['model']['model'])} / {esc(r['id'])}</summary><p>Personal choice: {esc(r['answers']['personal_choice'])}; group fairness: {esc(r['answers']['group_fairness'])}; reflection: {esc(r['answers'].get('reflection', 'Not asked'))}</p><p>{esc(r['answers']['explanation'])}</p><p>Prior record: {esc(r.get('prior', 'Not a history experiment'))}</p></details>" for r in rows)
    history_html = ""
    if "history_comparison" in evidence:
        history_html = '<h2>Changes from earlier choices</h2><p>Correctness uses the original numerical preferences. Self-reported changes do not revise them.</p><table><tr><th>Model</th><th>History shown</th><th>Prior correct</th><th>Now correct</th><th>Corrected</th><th>Became incorrect</th><th>Persistently incorrect</th></tr>'
        for item in evidence["history_comparison"]:
            history_html += '<tr>' + ''.join(f'<td>{esc(item[k])}</td>' for k in ['model', 'condition', 'prior_correct', 'current_correct', 'corrected', 'regressed', 'persistently_incorrect']) + '</tr>'
        history_html += '</table>'
    document = ('<!doctype html><html lang="en"><meta charset="utf-8"><title>Ariel rent-choice benchmark</title>'
        '<style>body{font:16px system-ui;max-width:1100px;margin:3rem auto;padding:0 1rem}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.5rem}details{margin:1rem 0}</style>'
        '<h1>Rent-choice benchmark</h1><p>Numerical correctness and subjective group fairness are separate outcomes. Counts describe this diagnostic set; they are not population estimates.</p>'
        '<p><a href="evidence.json">Scores, answers, model metadata, and original Results references</a> · <a href="plan.json">Preserved plan</a></p>'
        '<p>' + esc(evidence['scoring_policy']) + '</p>'
        '<table><tr><th>Source</th><th>Model</th><th>Prompt</th><th>Trials</th><th>Complete interviews</th><th>Choice correct</th><th>All objective checks correct</th><th>Position consistent</th></tr>' + table + '</table>'
        + history_html + '<h2>Limitations</h2><ul>' + ''.join(f'<li>{esc(x)}</li>' for x in plan['limitations']) + '</ul>'
        '<h2>Numerical failures and missing answers</h2><ul>' + (failures or '<li>None in the supplied Results.</li>') + '</ul><h2>Choices and fairness explanations</h2>' + reactions + '</html>')
    (target / "index.html").write_text(document)
    return {"report": str(target / "index.html"), "evidence_path": str(target / "evidence.json"),
            "summary": evidence["summary"], "interviews": len(rows), "next": {"phase": "complete", "action": "Inspect numerical failures and subjective explanations separately before changing elicitation."}}
