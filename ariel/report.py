from __future__ import annotations

import html
from pathlib import Path

from .common import file_hash, require, write_json
from .rent import verify


def build_report(store, output):
    if store.spec['type']!='rent':
        from .applications import report
        return report(store,output)
    run = store.current_run()
    require(run is not None, "Solve the current frozen preferences first.")
    snapshot = store.get("snapshots", run["snapshot_id"])
    spec, allocation = store.spec, run["allocation"]
    checks = verify(spec, snapshot["values"], allocation["assignment"], allocation["prices"])
    require(checks["passed"], "Saved allocation failed verification.", "verification_failed")
    reactions = next((r for r in reversed(store.records("reactions")) if r["run_id"] == run["id"]), None)
    directory = Path(output).resolve()
    require(not directory.exists(), "Use a new report output directory.", "already_exists")
    directory.mkdir(parents=True)
    evidence = {"study": spec, "snapshot": snapshot, "run": run, "reactions": reactions}
    write_json(directory / "evidence.json", evidence)
    esc = lambda value: html.escape(str(value))
    currency = esc(spec.get("currency", "USD"))
    source_names = {"fixture": "authored fixture", "llm": "LLM simulation", "human": "human response"}
    sources = ", ".join(f"{pid}: {source_names[source]}" for pid, source in snapshot["sources"].items())
    parts = ["<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>",
             "<title>Ariel rent division</title><style>body{font:17px system-ui;max-width:1050px;margin:3rem auto;padding:0 1rem;color:#17342c}"
             "table{border-collapse:collapse;width:100%;margin:1.5rem 0}th,td{text-align:left;padding:.6rem;border-bottom:1px solid #ccd8d3}"
             "th{background:#eaf2ee}h1,h2{color:#174e39}.note{padding:1rem;background:#f6f1dc}small{color:#52645b}</style><body>",
             f"<h1>{esc(spec.get('title', 'Rent division'))}</h1>",
             f"<p>Total rent: {spec['total_rent']:.2f} {currency}. Method: maximin envy-free rent division.</p>",
             "<p>Utilities equal each participant’s submitted room value minus its price. "
             "The algorithm maximizes the lowest utility among envy-free outcomes under the stated price policy.</p>",
             "<p class='note'>Preference sources: " + esc(sources) + ". "
             "Fixture inputs are fictional authored numbers. LLM responses describe model behavior, not observed human preferences.</p>",
             "<table><tr><th>Participant</th><th>Room</th><th>Solver price</th><th>Rounded payment</th><th>Utility at solver price</th></tr>"]
    for p in spec["participants"]:
        room = allocation["assignment"][p["id"]]
        parts.append(f"<tr><td>{esc(p.get('name', p['id']))}</td><td>{esc(room)}</td>"
                     f"<td>{allocation['prices'][room]:.6f}</td><td>{allocation['settlement_prices'][room]:.2f}</td>"
                     f"<td>{checks['utilities'][p['id']]:.6f}</td></tr>")
    parts.append("</table><h2>Submitted room valuations</h2><p>Each row sums to the total rent. "
                 "Values express that participant’s preferences, rather than an objective appraisal of the rooms.</p>"
                 "<table><tr><th>Participant</th>" + "".join(f"<th>{esc(r['id'])}</th>" for r in spec["rooms"]) + "</tr>")
    for p in spec["participants"]:
        parts.append(f"<tr><th>{esc(p.get('name', p['id']))}</th>" +
                     "".join(f"<td>{snapshot['values'][p['id']][r['id']]:.2f}</td>" for r in spec["rooms"]) + "</tr>")
    parts.extend(["</table><h2>Independent numerical checks</h2>",
                  f"<p>Envy-free: {checks['envy_free']}. Budget balanced: {checks['budget_balanced']}. "
                  f"Maximum envy: {checks['maximum_envy']:.8f}. Tolerance: {checks['tolerance']} {currency}.</p>",
                  "<p>Prices above are displayed to six decimals; checks use the full stored precision. "
                  "Cent-rounded payments sum to the total rent. Their maximum envy is "
                  f"{allocation['settlement_verification']['maximum_envy']:.8f} {currency}; "
                  f"envy-free at the same tolerance: {allocation['settlement_verification']['envy_free']}.</p>",
                  "<p>Maximin optimality is reported by the LP solver. The independent checks recompute feasibility and envy. "
                  "Under the quasi-linear model, an envy-free allocation is also Pareto efficient. "
                  "These guarantees concern submitted valuations and do not assert strategy-proofness or participant satisfaction.</p>",
                  "<h2>Each roommate’s comparison</h2><p>Every cell is the row participant’s value for that room minus its solver price. "
                  "The assigned room is bold. No alternative should have higher utility.</p><table><tr><th>Participant</th>"])
    parts.extend(f"<th>{esc(r['id'])}</th>" for r in spec["rooms"])
    parts.append("</tr>")
    for p in spec["participants"]:
        pid = p["id"]
        parts.append(f"<tr><th>{esc(p.get('name', pid))}</th>")
        for r in spec["rooms"]:
            rid = r["id"]
            content = f"{snapshot['values'][pid][rid] - allocation['prices'][rid]:.6f}"
            if allocation["assignment"][pid] == rid:
                content = f"<b>{content}</b>"
            parts.append(f"<td>{content}</td>")
        parts.append("</tr>")
    parts.append("</table><h2>Participant reactions</h2>")
    if reactions:
        parts.append("<p>Reactions concern the rounded payment proposal and are separate from the mathematical checks.</p>")
        for row in reactions["rows"]:
            answers = row["answers"]
            parts.append(f"<h3>{esc(row['participant_id'])} ({esc(row['source'])})</h3>"
                         f"<p>Fairness: {esc(answers['fairness'])}/7. Decision: {esc(answers['acceptance'])}.</p>"
                         f"<p>{esc(answers['explanation'])}</p>")
            if "preference_reflection" in answers:
                parts.append(f"<p>Preference reflection: {esc(answers['preference_reflection'])}.</p>")
                if row.get("revision_requested"):
                    parts.append("<p class='note'>This participant requests a new valuation round. The current allocation still uses the frozen values; the request has not changed them.</p>")
            if row.get("comprehension"):
                comprehension = row["comprehension"]
                parts.append(f"<p><small>Comprehension: payment direction correct: {comprehension['payment_direction_correct']}; "
                             f"net-benefit calculation correct: {comprehension['net_benefit_correct']}. "
                             "Incorrect answers are retained, not excluded from the report.</small></p>")
    else:
        parts.append("<p>No reactions collected for this allocation.</p>")
    parts.append("<h2>Assumptions and provenance</h2><ul>" + "".join(f"<li>{esc(a)}</li>" for a in allocation["assumptions"]) + "</ul>")
    parts.append(f"<p>Price policy: {esc(spec.get('price_policy', 'nonnegative'))}. "
                 f"Run: {esc(run['id'])}. Snapshot: {esc(snapshot['id'])}.</p>"
                 "<p>This organizer report contains all submitted valuations in its evidence download. "
                 "Review it before sharing with participants.</p>"
                 "<p><a href='evidence.json'>Full numerical evidence and provenance</a> · "
                 f"<a href='{allocation['reference']}'>Algorithm reference</a></p></body></html>")
    path = directory / "index.html"
    path.write_text("\n".join(parts))
    return store.add("reports", {"run_id": run["id"], "reactions_id": reactions["id"] if reactions else None,
                                 "path": str(path), "sha256": file_hash(path),
                                 "evidence_path": str(directory / "evidence.json"),
                                 "evidence_sha256": file_hash(directory / "evidence.json")})
