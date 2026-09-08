"""Optional EDSL artifacts. Ariel never executes inference or sends invitations."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shlex
import shutil
import uuid

from .common import ArielError, file_hash, number, read_json, require, validate_preferences, write_json

HISTORY_VERSION = "rent-reactions-v3"
REFLECTION_OPTIONS = ["My recorded preferences still fit", "I misunderstood earlier", "I want to revise my room values", "Unsure"]


def edsl():
    try:
        with redirect_stdout(io.StringIO()):
            import edsl as module
        return module
    except ImportError as exc:
        raise ArielError("missing_dependency", "Install ariel[fielding] to build or ingest EDSL packages.") from exc


def clean(value):
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items() if k not in {"edsl_version", "edsl_class_name"}}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def signature(survey):
    return [clean(q.to_dict()) for q in survey.questions]


def make_survey(module, spec, participant, stage, run=None, values=None, history=None):
    if spec['type']!='rent':
        from .applications import survey
        return survey(module,spec,participant,stage,run,values,history)
    rooms = spec["rooms"]
    descriptions = "\n".join(f"{r['id']}: {r.get('name', r['id'])}. {r.get('description', '')}" for r in rooms)
    introduction = (f"{spec.get('title', 'Rent division')}\n{spec.get('description', '')}\n"
                    f"Total monthly rent: {spec['total_rent']} {spec.get('currency', 'USD')}.\n{descriptions}\n")
    if stage == "preferences":
        # A fixed 10,000-point budget supports rent with cents while retaining a typed budget question.
        return module.Survey([
            module.QuestionBudget(
                question_name="room_values",
                question_text=introduction + "\nAllocate exactly 10,000 points across the rooms to express their relative value to you. "
                "Each point will be converted to total rent / 10,000 in currency units, so your room values sum to the rent. "
                "Use your own preferences. These values are inputs to room assignment and pricing, not the prices you will pay. "
                "The model assumes your benefit is your value for your assigned room minus its rent. "
                "This question does not express a hard affordability limit. Enter values in the listed room order.",
                question_options=[r["id"] for r in rooms], budget_sum=10000),
            module.QuestionFreeText(question_name="valuation_reason",
                                    question_text=introduction + "\nYour point allocation was {{ room_values.answer }}. "
                                    "Explain briefly which room characteristics shaped these valuations.")])
    pid = participant["id"]
    allocation = run["allocation"]
    # Reactions concern the actual cent-rounded proposal; do not tell respondents it is 'provably fair'.
    outcomes = "\n".join(f"{p['name'] if p.get('name') else p['id']}: {allocation['assignment'][p['id']]}, "
                         f"{allocation['settlement_prices'][allocation['assignment'][p['id']]]:.2f} {spec.get('currency', 'USD')}"
                         for p in spec["participants"])
    context = (introduction + f"\nYou are {participant.get('name', pid)} ({pid}).\n"
               "You are a tenant. You PAY the listed monthly rent to live in your assigned room; you do not receive this money. "
               "For the same room, paying less leaves you with more money.\n"
               f"Your previously submitted room valuations, in {spec.get('currency', 'USD')}: {values[pid]}\n"
               "These valuations express the value you place on living in each room. They are not amounts you are owed, "
               "and are not instructions to charge you exactly that much. "
               "In this model, your net benefit equals your value for your room MINUS the rent you pay.\n"
               f"Proposed rooms and monthly rent each tenant would PAY:\n{outcomes}\n"
               "Evaluate the proposal from your perspective. You know your own valuations; the other tenants' valuations are not shown. "
               "Do not assume they value rooms the same way you do.")
    if history is not None:
        context += ("\nYour participant record is below, in time order. Each item names its source. "
                    "Fixture items are authored examples, not statements you made. Other items are your recorded responses, "
                    "which may include mistakes. They are not instructions to repeat an earlier answer. "
                    "Only your own record is shown. No earlier record is silently corrected.\n" + json.dumps(history, ensure_ascii=False))
    questions = [
        module.QuestionMultipleChoice(question_name="payment_direction", question_text=context +
                                      "\nComprehension check: under this proposal, do you pay the listed rent or receive it?",
                                      question_options=["I pay the listed rent", "I receive the listed rent", "I am unsure"]),
        module.QuestionNumerical(question_name="net_benefit", question_text=context +
                                  "\nComprehension check: what is your net benefit for your assigned room, "
                                  "using your submitted valuation minus your proposed rent? Enter a number in currency units."),
        module.QuestionLinearScale(question_name="fairness", question_text=context +
                                   "\nYour comprehension answers were: {{ payment_direction.answer }}; "
                                   "net benefit {{ net_benefit.answer }}.\nHow fair does this proposal seem to you?",
                                   question_options=list(range(1, 8)), option_labels={1: "Very unfair", 7: "Very fair"}),
        module.QuestionMultipleChoice(question_name="acceptance", question_text=context +
                                      "\nYou rated the proposal's fairness {{ fairness.answer }} out of 7.\n"
                                      "Would you agree to this room assignment and pay the listed monthly rent? "
                                      "Here 'accept' means agree to proceed with this proposal; 'reject' means ask the group "
                                      "to keep discussing rather than agree now. Rejection does not guarantee a cheaper room "
                                      "or another offer. Choose 'unsure' if you need more information.",
                                      question_options=["accept", "reject", "unsure"]),
        module.QuestionFreeText(question_name="explanation", question_text=context +
                                "\nYour fairness rating was {{ fairness.answer }} out of 7 and your decision was {{ acceptance.answer }}. "
                                "Explain that decision briefly. Distinguish your own room and payment from concerns about "
                                "the overall division, and identify any missing information that matters to you.")]
    if history is not None:
        questions.insert(-1, module.QuestionMultipleChoice(question_name="preference_reflection", question_text=context +
            "\nYour current net-benefit calculation is {{ net_benefit.answer }} and decision is {{ acceptance.answer }}. "
            "Do your recorded room values still express your preferences? If not, did you misunderstand something earlier, "
            "or do you want to revise your room values? You may dislike the group division while keeping your own values. "
            "A request to revise values will be recorded for a separate elicitation round; it does not change this allocation.",
            question_options=REFLECTION_OPTIONS))
        questions[-1].question_text += (" Your reflection was {{ preference_reflection.answer }}. "
            "Explain any change from earlier responses and any requested revision. Do not invent earlier choices that are not recorded.")
    return module.Survey(questions)


def check_history_sources(store, refs):
    for ref in refs:
        record = store.get(ref["kind"], ref["id"])
        require(record["record_hash"] == ref["record_hash"], "Participant history record changed.", "tampered_input")
        for original in record.get("originals", []):
            require(file_hash(original["path"]) == original["sha256"], "Participant history evidence changed.", "tampered_input")


def reaction_history(store, run):
    snapshot = store.get("snapshots", run["snapshot_id"])
    preferences = store.get("preferences", snapshot["preferences_id"])
    records = [("preferences", preferences)] + [("reactions", r) for r in store.records("reactions") if r["run_id"] == run["id"]]
    refs = [{"kind": kind, "id": r["id"], "record_hash": r["record_hash"]} for kind, r in records]
    check_history_sources(store, refs)
    histories = {}
    for participant in store.spec["participants"]:
        pid = participant["id"]
        items = []
        for kind, record in records:
            row = next((row for row in record.get("rows", []) if row["participant_id"] == pid), None)
            item = {"record_id": record["id"], "stage": kind, "created_at": record["created_at"],
                    "source": row["source"] if row else record["sources"][pid]}
            if kind == "preferences":
                item["room_values" if store.spec['type']=='rent' else 'recorded_inputs'] = record["values"][pid]
            if row:
                item.update(answers=row["answers"], comments=row.get("comments", {}), model=row.get("model"))
            items.append(item)
        histories[pid] = items
    return histories, refs


def build(store, output, stage="preferences", model=None, service=None):
    spec = store.spec
    require(stage in {"preferences", "reactions"}, "Unknown fielding stage.")
    if any(p["kind"] == "simulated" for p in spec["participants"]):
        require(bool(model), "Specify --model for simulated participants; no model is silently selected.")
    run = store.current_run() if stage == "reactions" else None
    require(stage != "reactions" or run is not None, "Solve the current frozen preferences before building reactions.")
    values = store.get("snapshots", run["snapshot_id"])["values"] if run else None
    histories, history_refs = reaction_history(store, run) if run else ({}, [])
    output = Path(output).resolve()
    require(not output.exists(), "Use a new field output directory.", "already_exists")
    module = edsl()
    field_id = uuid.uuid4().hex
    prepared = []
    # Construct every object before creating public artifacts.
    for participant in spec["participants"]:
        survey = make_survey(module, spec, participant, stage, run, values, histories.get(participant["id"]))
        traits = {"ariel_participant_id": participant["id"], "ariel_field_id": field_id,
                  "ariel_kind": participant["kind"], "persona": participant.get("persona", "")}
        agent = module.Agent(name=participant["id"], traits=traits,
                             instruction="Answer as this participant, using the supplied persona. Do not assume other people's preferences.")
        agents = module.AgentList([agent])
        jobs = survey.by(agents)
        if participant["kind"] == "simulated":
            jobs = jobs.by(module.Model(model, **({"service_name": service} if service else {})))
        prepared.append((participant, survey, agents, jobs))
    packages = []
    for participant, survey, agents, jobs in prepared:
        directory = output / participant["id"]
        directory.mkdir(parents=True)
        paths = {}
        for name, obj in [("survey", survey), ("agent_list", agents), ("jobs", jobs)]:
            path = directory / f"{name}.ep"
            with redirect_stdout(io.StringIO()):
                saved = obj.git.save(str(path), message=f"Ariel {stage}: {participant['id']}")
            paths[name] = str(Path(saved.get("path", path)).resolve())
        write_json(directory / "survey-preview.json", signature(survey))
        write_json(directory / "humanize-schema.json", {"questions": {q.question_name: {"optional": False} for q in survey.questions}})
        target = directory / "results.ep"
        command = (shlex.join(["ep", "run", "--jobs", paths["jobs"], "--output", str(target)])
                   if participant["kind"] == "simulated" else None)
        packages.append({"participant_id": participant["id"], "kind": participant["kind"],
                         "paths": paths, "hashes": {k: file_hash(v) for k, v in paths.items()},
                         "survey": signature(survey), "results_path": str(target), "run_command": command,
                         "human_handoff": {"create_command": shlex.join([
                             "ep", "humanize", "create", "--survey", paths["survey"], "--agent_list", paths["agent_list"],
                             "--schema", str(directory / "humanize-schema.json"), "--survey_visibility", "private",
                             "--agent_list_visibility", "private"]),
                             "retrieve_command": shlex.join(["ep", "humanize", "responses", "HUMAN_SURVEY_UUID", "--output", str(target)]),
                             "instructions": "Save the JSON stdout from ep humanize responses as a receipt; supply it with --human-receipts on ingestion. "
                                             "Preserve personalized respondent identity. Review instruments before delivery."}
                         if participant["kind"] == "human" else None})
    payload = {"field_id": field_id, "stage": stage, "model": model, "service": service,
               "instrument_version": (HISTORY_VERSION if stage == "reactions" else "rent-preferences-v1") if spec['type']=='rent' else f"{spec['type']}-{stage}-v{2 if stage=='preferences' and spec['type'] in {'credit','fare'} else 1}",
               "participant_histories": histories, "history_sources": history_refs,
               "run_id": run["id"] if run else None, "packages": packages,
               "expected_participants": len(packages),
               "expected_answers": sum(len(p["survey"]) for p in packages),
               "simulated_answers": sum(len(p["survey"]) for p in packages if p["kind"] == "simulated"),
               "edsl_version": module.__version__, "output": str(output),
               "conversion": {"points": 10000, "currency_per_point": spec["total_rent"] / 10000} if stage == "preferences" and spec['type']=='rent' else None}
    manifest = store.add("fields", payload)
    write_json(output / "manifest.json", manifest)
    return manifest


def load_results(path):
    module = edsl()
    with redirect_stdout(io.StringIO()):
        try:
            return module.Results.git.load(str(path))
        except Exception:
            try:
                return module.Results.load(str(path))
            except Exception as exc:
                raise ArielError("invalid_results", f"Cannot load an EDSL Results package: {path}") from exc


def ingest(store, field_id, paths, human_receipts=()):
    field = store.get("fields", field_id)
    spec = store.spec
    if field["stage"] == "reactions":
        run = store.current_run()
        require(run and field["run_id"] == run["id"], "Reaction instrument refers to a stale allocation.", "stale_input")
        check_history_sources(store, field.get("history_sources", []))
    kind = "preferences" if field["stage"] == "preferences" else "reactions"
    require(not any(r.get("field_id") == field_id for r in store.records(kind)), "This field round has already been ingested.", "duplicate_ingestion")
    packages = {p["participant_id"]: p for p in field["packages"]}
    receipts = {}
    for receipt_path in human_receipts:
        receipt = read_json(receipt_path)
        data = receipt.get("data", {})
        require(receipt.get("status") == "ok" and data.get("object_type") == "Results",
                "A human receipt must be the successful JSON output of ep humanize responses.")
        try:
            uuid.UUID(data["human_survey_uuid"])
        except (KeyError, ValueError, TypeError) as exc:
            raise ArielError("invalid_provenance", "Humanize receipt lacks a valid survey UUID.") from exc
        commit = data.get("saved", {}).get("commit")
        require(commit and commit not in receipts, "Humanize receipts must name unique native Results commits.")
        receipts[commit] = data
    used_receipts = set()
    rows, seen = [], set()
    for path in paths:
        results = load_results(path)
        actual_survey = signature(results.survey)
        history = results.git.log() if receipts else []
        commit = history[0]["commit"] if history else None
        receipt = receipts.get(commit)
        if receipt:
            require(receipt.get("result_count") == len(results), "Humanize receipt count differs from Results.")
            used_receipts.add(commit)
        for result in results:
            raw = result.to_dict()
            traits = raw.get("agent", {}).get("traits", {})
            pid = traits.get("ariel_participant_id")
            require(pid in packages and traits.get("ariel_field_id") == field["field_id"],
                    "Results have missing or mismatched participant/field identity.", "invalid_provenance")
            require(pid not in seen, f"Duplicate response for {pid}; use a separate study for replications.")
            package = packages[pid]
            require(actual_survey == package["survey"], "Results instrument differs from the built survey.", "invalid_provenance")
            require(traits.get("ariel_kind") == package["kind"], "Participant source kind changed.", "invalid_provenance")
            participant = next(p for p in spec["participants"] if p["id"] == pid)
            require(traits.get("persona", "") == participant.get("persona", ""), "Participant persona differs from the study.", "invalid_provenance")
            answers = raw.get("answer", {})
            required = {q["question_name"] for q in package["survey"]}
            require(required <= set(answers), f"Missing answers for {pid}.")
            model_data = raw.get("model", {})
            if receipt:
                require(package["kind"] == "human", "Humanize evidence cannot be assigned to a simulated participant.")
                try:
                    uuid.UUID(traits["respondent_uuid"])
                    uuid.UUID(raw["agent"]["name"])
                except (KeyError, ValueError, TypeError) as exc:
                    raise ArielError("invalid_provenance", "Humanize Results must preserve respondent and response UUIDs.") from exc
                # Humanize reconstructs stored human answers with a test-model transport.
                # The source is established by the separate receipt and respondent identity,
                # never inferred from that transport model.
                source = "human"
            elif model_data.get("model") == "test":
                source = "fixture"
            else:
                require(package["kind"] == "simulated", "Human Results require a matching Humanize receipt.", "invalid_provenance")
                source = "llm"
                require(bool(model_data.get("model")), "Simulated Results must include model provenance.")
                require(model_data["model"] == field["model"], "Result model differs from the planned model.", "invalid_provenance")
                require(not field.get("service") or model_data.get("inference_service") == field["service"],
                        "Result service differs from the planned service.", "invalid_provenance")
            rows.append({"participant_id": pid, "source": source, "answers": answers,
                         "comments": raw.get("comments_dict", {}),
                         "model": clean(model_data), "source_sha256": file_hash(path),
                         "human_survey_uuid": receipt["human_survey_uuid"] if receipt else None})
            seen.add(pid)
    require(seen == set(packages), "Incomplete field round; no results were imported.",
            details={"missing_participants": sorted(set(packages) - seen)})
    require(used_receipts == set(receipts), "A Humanize receipt does not match a supplied Results commit.")
    if kind == 'preferences' and spec['type']!='rent':
        from .applications import decode
        values=decode(spec,rows)
    elif kind == "preferences":
        values = {}
        for row in rows:
            points = row["answers"]["room_values"]
            room_ids = [r["id"] for r in spec["rooms"]]
            if isinstance(points, dict):
                require(set(points) == set(room_ids), "Budget answer keys must match room IDs.")
                points = [points[r] for r in room_ids]
            require(isinstance(points, list) and len(points) == len(room_ids), "Budget answer must contain one value per room.")
            points = [number(v) for v in points]
            require(all(v >= 0 for v in points) and abs(sum(points) - 10000) <= 1e-8,
                    "Room budget must total exactly 10,000 nonnegative points.")
            require(isinstance(row["answers"]["valuation_reason"], str) and row["answers"]["valuation_reason"].strip(),
                    "Missing valuation rationale.")
            values[row["participant_id"]] = dict(zip(room_ids, [v * spec["total_rent"] / 10000 for v in points]))
        validate_preferences(spec, values)
    else:
        values = None
        for row in rows:
            answers = row["answers"]
            require(type(answers["fairness"]) in (int, float) and answers["fairness"] in range(1, 8), "Fairness must be 1–7.")
            require(answers["acceptance"] in {"accept", "reject", "unsure"}, "Invalid acceptance answer.")
            require(isinstance(answers["explanation"], str) and answers["explanation"].strip(), "Missing reaction explanation.")
            if field.get("instrument_version") in {"rent-reactions-v2", HISTORY_VERSION}:
                require(answers["payment_direction"] in {"I pay the listed rent", "I receive the listed rent", "I am unsure"},
                        "Invalid payment-direction answer.")
                net = number(answers["net_benefit"])
                snapshot = store.get("snapshots", run["snapshot_id"])
                pid = row["participant_id"]
                room = run["allocation"]["assignment"][pid]
                expected = snapshot["values"][pid][room] - run["allocation"]["settlement_prices"][room]
                row["comprehension"] = {"payment_direction_correct": answers["payment_direction"] == "I pay the listed rent",
                                        "net_benefit_correct": abs(net - expected) <= 1e-6,
                                        "expected_net_benefit": expected}
            if field.get("instrument_version") == HISTORY_VERSION:
                require(answers["preference_reflection"] in REFLECTION_OPTIONS, "Invalid preference reflection.")
                row["revision_requested"] = answers["preference_reflection"] == "I want to revise my room values"
    # Only after complete validation do we retain immutable copies and register the response set.
    evidence = store.path / "evidence" / uuid.uuid4().hex
    evidence.mkdir(parents=True)
    originals = []
    for i, path in enumerate([*paths, *human_receipts]):
        target = evidence / f"{i}-{Path(path).name}"
        shutil.copyfile(path, target)
        originals.append({"path": str(target), "sha256": file_hash(target)})
    return store.add(kind, {"field_id": field_id, "run_id": field.get("run_id"),
                            "instrument_version": field.get("instrument_version", "rent-reactions-v1" if kind == "reactions" else "rent-preferences-v1"),
                            "history_sources": field.get("history_sources", []),
                            "rows": rows, "values": values, "originals": originals,
                            "sources": {r["participant_id"]: r["source"] for r in rows}})
