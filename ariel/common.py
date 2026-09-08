from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path


class ArielError(Exception):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


def require(condition, message, code="invalid_input", details=None):
    if not condition:
        raise ArielError(code, message, details)


def read_json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise ArielError("invalid_file", f"Cannot read JSON at {path}: {exc}") from exc


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation: public evidence must never silently replace a prior file.
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", value),
            "IDs must start with a letter and contain only letters, digits, _ or -.")
    return value


def number(value):
    require(isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value), "Expected a finite number.")
    return float(value)


def validate_spec(spec):
    require(isinstance(spec, dict), "Study specification must be an object.")
    if spec.get('type') in {'goods','chores','credit','fare'}:
        from .domains import validate_spec as validate
        return validate(spec)
    allowed = {"type", "title", "description", "currency", "total_rent", "price_policy", "participants", "rooms"}
    require(not set(spec) - allowed, "Unsupported specification fields; constraints cannot be silently ignored.",
            details={"unknown_fields": sorted(set(spec) - allowed)})
    require(spec.get("type") == "rent", "Supported problem types are rent, goods, chores, credit, and fare.")
    rent = number(spec.get("total_rent"))
    require(0 < rent <= 1e9 and abs(rent * 100 - round(rent * 100)) < 1e-5,
            "Total rent must be positive, at most 1 billion, and have at most two decimal places.")
    require(spec.get("price_policy", "nonnegative") in {"nonnegative", "unrestricted"},
            "price_policy must be nonnegative or unrestricted.")
    require(isinstance(spec.get("currency", "USD"), str), "currency must be a string.")
    for key in ("title", "description"):
        require(isinstance(spec.get(key, ""), str), f"{key} must be a string.")
    participants, rooms = spec.get("participants"), spec.get("rooms")
    require(isinstance(participants, list) and isinstance(rooms, list), "Supply participants and rooms lists.")
    require(2 <= len(participants) <= 50 and len(participants) == len(rooms),
            "Rent division needs 2–50 participants and exactly one room per participant.")
    for entities, keys in [(participants, {"id", "name", "kind", "persona"}),
                           (rooms, {"id", "name", "description"})]:
        seen = set()
        for item in entities:
            require(isinstance(item, dict) and not set(item) - keys, "Unsupported participant or room fields.")
            key = identifier(item.get("id"))
            require(key not in seen, f"Duplicate ID: {key}")
            seen.add(key)
            for field in keys - {"id"}:
                require(isinstance(item.get(field, ""), str), f"{field} must be a string.")
    for participant in participants:
        require(participant.get("kind") in {"human", "simulated"}, "Every participant needs kind: human or simulated.")
        if participant["kind"] == "simulated":
            require(bool(participant.get("persona", "").strip()), "Simulated participants need an explicit persona.")
    return spec


def validate_preferences(spec, values):
    if spec['type'] != 'rent':
        from .domains import validate_preferences as validate
        return validate(spec,values)
    require(isinstance(values, dict), "Valuations must be keyed by participant and room ID.")
    pids = {p["id"] for p in spec["participants"]}
    rids = {r["id"] for r in spec["rooms"]}
    require(set(values) == pids, "Valuations must cover every participant exactly once.",
            details={"missing": sorted(pids - set(values)), "unexpected": sorted(set(values) - pids)})
    for pid, row in values.items():
        require(isinstance(row, dict) and set(row) == rids, f"{pid}: valuations must cover every room.")
        nums = [number(v) for v in row.values()]
        require(all(v >= 0 for v in nums), "Room valuations must be nonnegative.")
        require(abs(sum(nums) - spec["total_rent"]) <= 1e-6,
                f"{pid}: valuations must sum to total rent; no automatic normalization is performed.")
    return values
