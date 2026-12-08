"""provenance-writer: assembles and writes `.provenance.json` and the
sealed counterpart `.sealed-provenance.json` from other components'
already-produced results. Collects, never invents."""

from __future__ import annotations

import dataclasses
import enum
import json
import math
import pathlib
import re
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PIPELINE_VERSION = "v1"

USAGE = "usage: hotdocs provenance write <component-id> [--repo-root=<dir>]"


class MissingInputError(Exception):
    """A required upstream result was absent."""


class InvalidSealedInputError(Exception):
    """The sealed inputs would not yield a valid sealed provenance manifest."""


@dataclasses.dataclass
class ProvenanceInputs:
    component_id: Any
    generation_result: Any
    verification_report: Any
    license_scan_result: Any
    secret_scan_result: Any
    provenance_hit: Any
    attempts: Any
    gate_versions: Any
    attempt_history: Any = None
    spec_bundle_parts: Any = None


@dataclasses.dataclass
class SealedProvenanceInputs:
    component_id: Any
    owners: Any
    source_path: Any
    source_hash: Any
    verifier_version: Any
    verification_report: Any


def _get(obj, name):
    """Dual dict-or-attribute access; an absent field reads as None."""
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def to_json(value):
    """Convert a value into one json.dumps accepts (json-values.md)."""
    if isinstance(value, float):
        if math.isfinite(value):
            return value
        return repr(value)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): to_json(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(v) for v in value]
        return sorted(items, key=lambda i: json.dumps(i, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, pathlib.PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return to_json(value.value)
    if callable(getattr(value, "to_dict", None)):
        return to_json(value.to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: to_json(getattr(value, f.name))
            for f in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            k: to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_ATTEMPT_KEYS = (
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
)


def write_provenance(component_id: str, inputs, repo_root: Path) -> None:
    in_component_id = _get(inputs, "component_id")
    generation_result = _get(inputs, "generation_result")
    verification_report = _get(inputs, "verification_report")
    license_scan_result = _get(inputs, "license_scan_result")
    secret_scan_result = _get(inputs, "secret_scan_result")
    provenance_hit = _get(inputs, "provenance_hit")
    attempts = _get(inputs, "attempts")
    gate_versions = _get(inputs, "gate_versions")
    attempt_history = _get(inputs, "attempt_history")
    spec_bundle_parts = _get(inputs, "spec_bundle_parts")

    required = {
        "component_id": in_component_id,
        "generation_result": generation_result,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": provenance_hit,
        "attempts": attempts,
        "gate_versions": gate_versions,
    }
    for name, value in required.items():
        if value is None:
            raise MissingInputError(f"missing required input: {name}")
    if verification_report is None and _get(generation_result, "files"):
        raise MissingInputError(
            "missing required input: verification_report "
            "(generation_result.files is non-empty)"
        )

    mode = _get(generation_result, "mode")
    if mode is None:
        mode = "single"

    history = []
    for entry in attempt_history or []:
        history.append({key: _get(entry, key) for key in _ATTEMPT_KEYS})

    assets = _get(verification_report, "assets")
    if assets is None:
        assets = []
    drivers = _get(verification_report, "drivers")
    if drivers is None:
        drivers = []

    run_slug = str(in_component_id).removeprefix("comp-")

    manifest = {
        "spec_bundle_hash": _get(generation_result, "spec_bundle_hash"),
        "spec_bundle_parts": spec_bundle_parts,
        "model_pin": _get(generation_result, "model"),
        "prompt_version": _get(generation_result, "prompt_version"),
        "retry_feedback": _get(generation_result, "retry_feedback"),
        "generation": {
            "mode": mode,
            "generator_version": _get(gate_versions, "generator"),
            "transcript_sha256": _get(generation_result, "transcript_sha256"),
            "turns": _get(generation_result, "turns"),
            "tool_calls": _get(generation_result, "tool_calls"),
            "isolation": _get(generation_result, "isolation"),
        },
        "attempts": attempts,
        "attempt_history": history,
        "pipeline_version": PIPELINE_VERSION,
        "gate_versions": gate_versions,
        "provenance_hit": provenance_hit,
        "generated_at": _now(),
        "verification_run_id": f"{run_slug}-attempt-{attempts}",
        "verification_report": verification_report,
        "license_scan": license_scan_result,
        "secret_scan": secret_scan_result,
        "assets": assets,
        "drivers": drivers,
    }
    text = json.dumps(to_json(manifest), indent=2) + "\n"

    slug = component_id.removeprefix("comp-")
    root = Path(repo_root)
    for top in ("gen", "verification"):
        directory = root / top / slug
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ".provenance.json").write_text(text, encoding="utf-8")


_COMPONENT_ID_RE = r"^comp-[a-z0-9]+(-[a-z0-9]+)*$"
_OWNER_RE = r"^[a-z0-9]+(-[a-z0-9]+)*$"
_SOURCE_PATH_RE = r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?$"
_SOURCE_HASH_RE = r"^sha256:[0-9a-f]{64}$"
_VERIFIER_VERSION_RE = r"^verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+$"


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def write_sealed_provenance(component_id: str, inputs, repo_root: Path) -> None:
    fields = {
        name: _get(inputs, name)
        for name in (
            "component_id",
            "owners",
            "source_path",
            "source_hash",
            "verifier_version",
            "verification_report",
        )
    }
    for name, value in fields.items():
        if value is None:
            raise InvalidSealedInputError(f"missing input: {name}")
    if component_id != fields["component_id"]:
        raise InvalidSealedInputError("component_id differs from inputs.component_id")

    if not _matches(_COMPONENT_ID_RE, fields["component_id"]):
        raise InvalidSealedInputError("invalid component_id")
    owners = fields["owners"]
    if not isinstance(owners, (list, tuple)) or not owners:
        raise InvalidSealedInputError("owners must be a non-empty list")
    for owner in owners:
        if not _matches(_OWNER_RE, owner):
            raise InvalidSealedInputError("invalid owners entry")
    source_path = fields["source_path"]
    if not _matches(_SOURCE_PATH_RE, source_path) or source_path.split("/")[0] == "gen":
        raise InvalidSealedInputError("invalid source_path")
    if not _matches(_SOURCE_HASH_RE, fields["source_hash"]):
        raise InvalidSealedInputError("invalid source_hash")
    if not _matches(_VERIFIER_VERSION_RE, fields["verifier_version"]):
        raise InvalidSealedInputError("invalid verifier_version")

    report = fields["verification_report"]
    criteria = _get(report, "criteria")
    if not isinstance(criteria, (list, tuple)) or not criteria:
        raise InvalidSealedInputError("verification_report has no criteria")
    passed = 0
    for entry in criteria:
        result = _get(entry, "result")
        if result not in ("pass", "fail", "skipped"):
            raise InvalidSealedInputError("invalid criterion result")
        if result == "pass":
            passed += 1
    total = len(criteria)
    overall = _get(report, "overall")
    if overall not in ("pass", "fail"):
        raise InvalidSealedInputError("invalid overall")
    if overall == "pass" and passed != total:
        raise InvalidSealedInputError("overall pass requires every criterion to pass")

    manifest = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": fields["component_id"],
        "owners": owners,
        "source_path": source_path,
        "source_hash": fields["source_hash"],
        "verifier_version": fields["verifier_version"],
        "characterization": {
            "overall": overall,
            "criteria_passed": passed,
            "criteria_total": total,
        },
        "written_at": _now(),
    }
    text = json.dumps(to_json(manifest), indent=2) + "\n"
    directory = Path(repo_root) / source_path
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ".sealed-provenance.json").write_text(text, encoding="utf-8")


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if list(argv[:2]) != ["provenance", "write"]:
        return _usage_error("expected 'provenance write'")
    rest = list(argv[2:])
    positionals = []
    repo_root = "."
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--repo-root="):
            repo_root = token[len("--repo-root="):]
        elif token == "--repo-root":
            if i + 1 >= len(rest):
                return _usage_error("--repo-root requires a value")
            i += 1
            repo_root = rest[i]
        elif token.startswith("--"):
            return _usage_error(f"unrecognized argument: {token}")
        else:
            positionals.append(token)
        i += 1
    if len(positionals) != 1:
        return _usage_error("expected exactly one <component-id>")
    try:
        inputs = json.loads(sys.stdin.read())
    except json.JSONDecodeError as exc:
        return _usage_error(f"malformed JSON on stdin: {exc}")
    try:
        write_provenance(positionals[0], inputs, Path(repo_root))
    except MissingInputError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0
