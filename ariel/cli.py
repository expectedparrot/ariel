"""One JSON envelope per command, with an explicit external EDSL handoff."""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shlex
import sys

from . import __version__
from .common import ArielError, file_hash, read_json, require, validate_preferences, write_json
from .example import specification, valuations
from .rent import solve, verify
from .store import Store


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ArielError("usage_error", message)


def parser():
    p = Parser(description="Agent-first fair division. Commands return JSON; use guide and next to start.")
    p.add_argument("-C", "--project", default=".", help="Study directory")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ["guide", "next", "version", "capabilities", "status"]:
        item=sub.add_parser(name)
        if name=='guide': item.add_argument('--type',choices=['rent','goods','chores','credit','fare'],default='rent')
    init = sub.add_parser("init")
    init.add_argument("--spec", required=True)
    example = sub.add_parser("example")
    example.add_argument("output")
    example.add_argument('--type',choices=['rent','goods','chores','credit','fare'],default='rent')
    demo = sub.add_parser("demo")
    demo.add_argument("output")
    demo.add_argument('--type',choices=['rent','goods','chores','credit','fare'],default='rent')
    prefs = sub.add_parser("preferences").add_subparsers(dest="action", required=True)
    imp = prefs.add_parser("import")
    imp.add_argument("path")
    imp.add_argument("--source", choices=["human", "fixture"], required=True)
    prefs.add_parser("freeze")
    field = sub.add_parser("field").add_subparsers(dest="action", required=True)
    build = field.add_parser("build")
    build.add_argument("--stage", choices=["preferences", "reactions"], default="preferences")
    build.add_argument("--model")
    build.add_argument("--service", help="EDSL inference service; supply it to avoid model-service discovery")
    build.add_argument("--output", required=True)
    ingest = field.add_parser("ingest")
    ingest.add_argument("field_id")
    ingest.add_argument("--results", nargs="+", required=True)
    ingest.add_argument("--human-receipts", nargs="*", default=[], help="Saved JSON output of ep humanize responses, for human source attribution")
    sub.add_parser("solve")
    checks = sub.add_parser("verify")
    checks.add_argument("--run")
    report = sub.add_parser("report")
    report.add_argument("--output", required=True)
    benchmark = sub.add_parser("benchmark").add_subparsers(dest="action", required=True)
    bench_build = benchmark.add_parser("build")
    bench_build.add_argument("--models", nargs="+", required=True)
    bench_build.add_argument("--repeats", type=int, default=3)
    bench_build.add_argument("--output", required=True)
    history = benchmark.add_parser("history")
    history.add_argument("plan")
    history.add_argument("--results", nargs="+", required=True)
    history.add_argument("--output", required=True)
    bench_next = benchmark.add_parser("next")
    bench_next.add_argument("plan")
    bench_ingest = benchmark.add_parser("ingest")
    bench_ingest.add_argument("plan")
    bench_ingest.add_argument("--results", nargs="+", required=True)
    bench_ingest.add_argument("--output", required=True)
    bench_ingest.add_argument("--allow-partial-answers", action="store_true", help="Retain missing answers as failures; still require every planned trial and all provenance checks")
    return p


def command(store, *args):
    return shlex.join(["ariel", "-C", str(store.root), *args])


def next_action(store):
    if not store.exists:
        return {"phase": "define", "missing_decisions": ["Problem type: rent, goods, chores, credit, or fare", "Participants and problem inputs", "Human or simulated participants", "Simulated personas, if applicable"],
                "action": "Create a specification using ariel guide --type TYPE; then initialize the study.",
                "command": command(store, "init", "--spec", "study.json")}
    store.spec
    preferences = store.latest("preferences")
    fields = store.records("fields")
    pending = next((f for f in reversed(fields) if f["stage"] == "preferences"), None)
    if pending and not any(p.get("field_id") == pending["id"] for p in store.records("preferences")):
        return field_next(store, pending)
    if not preferences:
        return {"phase": "elicit", "action": "Build an elicitation round, or import explicit complete human/fixture valuations.",
                "command": command(store, "field", "build", "--model", "MODEL", "--output", str(store.root / "field-preferences")),
                "missing_decisions": ["Choose a model for simulated participants"] if any(p["kind"] == "simulated" for p in store.spec["participants"]) else []}
    if not store.current_snapshot():
        return {"phase": "freeze", "action": "Freeze the validated preference set before allocating.",
                "command": command(store, "preferences", "freeze")}
    run = store.current_run()
    if not run:
        return {"phase": "allocate", "action": "Compute and independently check the allocation.", "command": command(store, "solve")}
    reactions = next((r for r in reversed(store.records("reactions")) if r["run_id"] == run["id"]), None)
    reaction_field = next((f for f in reversed(fields) if f["stage"] == "reactions" and f["run_id"] == run["id"]), None)
    if reaction_field and not any(r.get("field_id") == reaction_field["id"] for r in store.records("reactions")):
        return field_next(store, reaction_field)
    reports = [r for r in store.records("reports") if r["run_id"] == run["id"] and r["reactions_id"] == (reactions["id"] if reactions else None)]
    for report in reports:
        for path_key, hash_key in [("path", "sha256"), ("evidence_path", "evidence_sha256")]:
            require(Path(report[path_key]).is_file() and file_hash(report[path_key]) == report[hash_key],
                    "A saved report is missing or modified.", "tampered_input")
    if not reports:
        target = store.root / "reports" / (run["id"] + ("-reactions-" + reactions["id"] if reactions else ""))
        return {"phase": "report", "action": "Save the organizer report with numerical evidence.",
                "command": command(store, "report", "--output", str(target))}
    if reactions:
        revisions = [r["participant_id"] for r in reactions["rows"] if r.get("revision_requested")]
        if revisions:
            return {"phase": "preference_review", "action": "Review the requested valuation revisions. The current allocation still uses the frozen values. If proceeding, collect a complete new preference round before freezing and solving again.",
                    "participants": revisions, "report": reports[-1]["path"]}
        return {"phase": "complete", "action": "Allocation, verification, reactions, and report are saved.", "report": reports[-1]["path"]}
    model = next((f["model"] for f in reversed(fields) if f.get("model")), "MODEL")
    return {"phase": "reactions", "action": "The allocation report is ready. Build a follow-up to collect participant reactions.",
            "command": command(store, "field", "build", "--stage", "reactions", "--model", model,
                               "--output", str(store.root / f"field-reactions-{run['id']}")),
            "report": reports[-1]["path"], "optional": True}


def field_next(store, field):
    return {"phase": "awaiting_" + field["stage"],
            "action": "Inspect the instruments and execution plan. Execute simulated jobs externally through ep; host human instruments through Humanize. Then import the complete round.",
            "field_id": field["id"], "external_commands": [p["run_command"] for p in field["packages"] if p["run_command"]],
            "human_packages": [p for p in field["packages"] if p["kind"] == "human"],
            "expected_answers": field["expected_answers"],
            "command": command(store, "field", "ingest", field["id"], "--results", *[p["results_path"] for p in field["packages"]])}


def freeze(store):
    preferences = store.latest("preferences")
    require(preferences is not None, "Import complete preferences first.")
    validate_preferences(store.spec, preferences["values"])
    for item in preferences.get("originals", []):
        require(file_hash(item["path"]) == item["sha256"], "Original response evidence changed.", "tampered_input")
    current = store.current_snapshot()
    return current or store.add("snapshots", {"preferences_id": preferences["id"], "values": preferences["values"],
                                              "sources": preferences["sources"]})


def allocate(store):
    snapshot = store.current_snapshot()
    require(snapshot is not None, "Freeze the latest preferences before solving.", "stale_or_missing_snapshot")
    if store.current_run(): return store.current_run()
    if store.spec['type']=='rent': allocation=solve(store.spec,snapshot['values'])
    else:
        from .domains import solve as domain_solve
        allocation=domain_solve(store.spec,snapshot['values'])
    return store.add('runs',{'snapshot_id':snapshot['id'],'allocation':allocation})


def import_preferences(store, path, source):
    spec = store.spec
    values = validate_preferences(spec, read_json(path))
    require(source != "human" or all(p["kind"] == "human" for p in spec["participants"]),
            "Human imports require human participants. Use field ingestion for mixed studies and LLM Results.")
    record = store.add("preferences", {"values": values, "sources": {p["id"]: source for p in spec["participants"]},
                                       "imported_path": str(Path(path).resolve()), "imported_sha256": file_hash(path)})
    return record


def dispatch(args, store):
    name = args.command
    if name == "benchmark":
        from . import benchmark
        if args.action == "build":
            return benchmark.build(args.output, args.models, args.repeats)
        if args.action == "history":
            from .history import build
            return build(args.plan, args.results, args.output)
        if args.action == "next":
            return benchmark.next_action(args.plan)
        return benchmark.ingest(args.plan, args.results, args.output, args.allow_partial_answers)
    if name == "version":
        return {"version": __version__}
    if name == "capabilities":
        return {"problem_types": ["rent","goods","chores","credit","fare"], "participation": ["human", "simulated", "mixed"],
                "methods": ["rent-maximin-envy-free-v1","goods-mnw-exhaustive-v1","chores-bivalued-exhaustive-v1","credit-impartial-ratios-v1","fare-shapley-exact-v1"], "edsl_execution": "external",
                "benchmarks": ["rent-choice-benchmark-v1", "rent-choice-history-v1"],
                "unsupported": ["shared rooms", "hard budgets", "exclusions", "weighted entitlements", "general chore costs", "live routing"],
                "limits": {'goods_assignments':100000,'chores_assignments':10000,'fare_passengers':7,'credit_contributors':'3–12; 3 may leave credit unallocated'}}
    if name == "guide":
        if args.type!='rent':
            from .applications import example
            spec,values=example(args.type)
            return {'purpose':f'Agent-first {args.type} division with separate inputs, allocation checks, and reactions.',
                    'specification_example':spec,'preference_format':values,'workflow':['define','elicit','freeze','solve','verify','report','reactions'],
                    'example_command':f'ariel demo --type {args.type} {args.type}-demo',
                    'entrypoint':'Use ariel -C STUDY next after each action. EDSL execution is external; example values are fixtures.'}
        return {"purpose": "Help people define a rent division, collect preferences, allocate, verify, and explain.",
                "workflow": ["define", "elicit", "validate", "freeze", "allocate", "verify", "report", "reactions"],
                "entrypoint": "Run ariel -C STUDY next after each stage; reuse information already supplied by the user.",
                "specification_example": specification(),
                "preference_format": valuations(),
                "rules": ["Every roommate's nonnegative room valuations must sum to total rent.",
                          "The default nonnegative price policy may be infeasible; unrestricted explicitly permits subsidies.",
                          "Model responses, human responses, and authored fixtures retain separate source labels.",
                          "EDSL budget answers use 10,000 points and a recorded conversion to currency.",
                          "Execute EDSL outside Ariel. Building an instrument does not send invitations or incur inference cost.",
                          "Use a new project for changes to participants, rooms, policy, or personas; never edit .ariel bookkeeping.",
                          "New preference imports make prior snapshots, runs, and reaction instruments stale.",
                          "Fairness of submitted valuations and subjects' reported satisfaction are separate outcomes."],
                "example_command": "ariel demo rent-demo",
                "benchmark_command": "ariel benchmark build --models MODEL --repeats 3 --output benchmark",
                "reference": "https://procaccia.info/wp-content/uploads/2017/11/rent.pdf"}
    if name == "next":
        return next_action(store)
    if name == "status":
        return {"study": store.spec, "next": next_action(store),
                "counts": {k: len(store.records(k)) for k in ["preferences", "snapshots", "runs", "fields", "reactions", "reports"]}}
    if name == "init":
        return {"study": store.init(read_json(args.spec)), "project": str(store.root)}
    if name in {"example", "demo"}:
        if args.type=='rent': example_spec,example_values=specification(),valuations()
        else:
            from .applications import example
            example_spec,example_values=example(args.type)
        target = Path(args.output).resolve()
        require(not target.exists(), "Use a new example directory.", "already_exists")
        target.mkdir(parents=True)
        write_json(target / "study.json", example_spec)
        write_json(target / "fixture-valuations.json", example_values)
        example_store = Store(target)
        example_store.init(example_spec)
        if name == "example":
            return {"project": str(target), "study": str(target / "study.json"), "next": next_action(example_store)}
        from .report import build_report
        import_preferences(example_store, target / "fixture-valuations.json", "fixture")
        freeze(example_store)
        run = allocate(example_store)
        report = build_report(example_store, target / "report")
        return {"project": str(target), "source": "fixture", "model_calls": 0,
                "run": run, "report": report["path"], "next": next_action(example_store)}
    if name == "preferences":
        return freeze(store) if args.action == "freeze" else import_preferences(store, args.path, args.source)
    if name == "field":
        from .fielding import build, ingest
        return build(store, args.output, args.stage, args.model, args.service) if args.action == "build" else ingest(store, args.field_id, args.results, args.human_receipts)
    if name == "solve":
        return allocate(store)
    if name == "verify":
        run = store.get("runs", args.run) if args.run else store.current_run()
        require(run is not None, "No current allocation to verify.")
        snapshot = store.get("snapshots", run["snapshot_id"])
        allocation = run["allocation"]
        if store.spec['type']!='rent':
            from .domains import verify as domain_verify
            return {'run_id':run['id'],'verification':domain_verify(store.spec,snapshot['values'],allocation)}
        return {"run_id": run["id"], "exact": verify(store.spec, snapshot["values"], allocation["assignment"], allocation["prices"]),
                "settlement": verify(store.spec, snapshot["values"], allocation["assignment"], allocation["settlement_prices"])}
    if name == "report":
        from .report import build_report
        return build_report(store, args.output)
    raise ArielError("unknown_command", name)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    envelope = {"schema_version": 1, "command": None, "status": "ok", "argv": argv,
                "data": {}, "artifacts": [], "warnings": [], "errors": [], "next_steps": []}
    exit_code = 0
    try:
        args = parser().parse_args(argv)
        envelope["command"] = args.command + (" " + args.action if hasattr(args, "action") else "")
        store = Store(args.project)
        with redirect_stdout(io.StringIO()):
            data = dispatch(args, store)
            # Guidance should not change a successful mutation into a failure after it was committed.
            next_step = None
            if args.command == "benchmark":
                next_step = data.get("next")
            elif args.command not in {"guide", "next", "version", "capabilities", "status", "example", "demo"}:
                try:
                    next_step = next_action(store)
                except ArielError as exc:
                    envelope["warnings"].append(f"Action completed; next-step inspection failed: {exc}")
        envelope["data"] = data
        envelope["next_steps"] = [next_step] if next_step else []
        allocation = data.get("allocation", {})
        envelope["warnings"].extend(allocation.get("warnings", []))
        for key in ("path", "output", "report", "evidence_path"):
            if isinstance(data.get(key), str):
                envelope["artifacts"].append({"kind": key, "path": data[key]})
    except ArielError as exc:
        exit_code = 2
        envelope["status"] = "error"
        envelope["errors"] = [{"code": exc.code, "message": str(exc), "details": exc.details}]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        exit_code = 2
        envelope["status"] = "error"
        envelope["errors"] = [{"code": "operation_failed", "message": str(exc)}]
    print(json.dumps(envelope, allow_nan=False))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
