"""Canonical JSON helpers for simulation documents."""

import hashlib
import json


class SimulationError(ValueError):
    """A scenario, command, or save failed validation."""


def canonical_bytes(document) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(data: bytes):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise SimulationError(f"Duplicate JSON field: {key}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise SimulationError(f"Invalid JSON number: {value}")

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=invalid_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise SimulationError("Invalid simulation JSON") from exc


def require_fields(document, *fields):
    if type(document) is not dict or document.keys() != set(fields):
        raise SimulationError(f"Expected fields: {', '.join(fields)}")
