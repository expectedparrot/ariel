"""Immutable, content-checked project records; every derived object names its inputs."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import uuid

from .common import digest, read_json, require, validate_spec, write_json


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.path = self.root / ".ariel"

    @property
    def exists(self):
        return (self.path / "study.json").is_file()

    def init(self, spec):
        validate_spec(spec)
        require(not self.path.exists(), "Ariel project already exists here.", "already_exists")
        self.root.mkdir(parents=True, exist_ok=True)
        write_json(self.path / "study.json", {"schema_version": 1, "spec": spec, "hash": digest(spec)})
        return self.spec

    @property
    def spec(self):
        require(self.exists, "Initialize a study first.", "missing_project")
        data = read_json(self.path / "study.json")
        require(digest(data["spec"]) == data["hash"], "Study definition changed outside the CLI.", "tampered_input")
        return validate_spec(data["spec"])

    def add(self, kind, payload):
        record = {"schema_version": 1, "id": uuid.uuid4().hex,
                  "created_at": datetime.now(timezone.utc).isoformat(),
                  "study_hash": digest(self.spec), **payload}
        record["record_hash"] = digest(record)
        write_json(self.path / kind / f"{record['id']}.json", record)
        return record

    def records(self, kind):
        records = []
        for path in (self.path / kind).glob("*.json"):
            record = read_json(path)
            require(record.get("record_hash") == digest({k: v for k, v in record.items() if k != "record_hash"}),
                    f"Modified {kind} record: {path}", "tampered_input")
            require(record["study_hash"] == digest(self.spec), "Record refers to another study revision.", "stale_input")
            records.append(record)
        return sorted(records, key=lambda r: (r["created_at"], r["id"]))

    def get(self, kind, record_id):
        for record in self.records(kind):
            if record["id"] == record_id:
                return record
        require(False, f"Unknown {kind} ID: {record_id}", "missing_record")

    def latest(self, kind):
        records = self.records(kind)
        return records[-1] if records else None

    def current_snapshot(self):
        preferences = self.latest("preferences")
        snapshots = self.records("snapshots")
        return next((s for s in reversed(snapshots) if preferences and s["preferences_id"] == preferences["id"]), None)

    def current_run(self):
        snapshot = self.current_snapshot()
        return next((r for r in reversed(self.records("runs")) if snapshot and r["snapshot_id"] == snapshot["id"]), None)
