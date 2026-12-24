"""Provenance writer: assembles and writes provenance manifests.

Collects every other gate component's already-produced output into the
canonical `.provenance.json` schema and writes it to both required
locations; also writes a sealed component's `.sealed-provenance.json`.
It never invents data: a missing required input raises.
"""

from __future__ import annotations

import dataclasses
import enum
import hashlib
import json
import math
import os
import re
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path, PurePath
from typing import Any

import yaml

PIPELINE_VERSION = "v1"

USAGE = "usage: hotdocs provenance write <component-id> [--repo-root=<dir>]"

_COMPONENT_ID_RE = r"comp-[a-z0-9]+(-[a-z0-9]+)*"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_SOURCE_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_VERSION_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"


class MissingInputError(Exception):
    """A required upstream result was absent."""


class InvalidSealedInputError(Exception):
    """Sealed provenance inputs that would not yield a valid manifest."""


@dataclasses.dataclass
class ProvenanceInputs:
    component_id: Any = None
    generation_result: Any = None
    verification_report: Any = None
    license_scan_result: Any = None
    secret_scan_result: Any = None
    provenance_hit: Any = None
    attempts: Any = None
    attempt_history: Any = None
    gate_versions: Any = None
    spec_bundle_parts: Any = None


@dataclasses.dataclass
class SealedProvenanceInputs:
    component_id: Any = None
    owners: Any = None
    source_path: Any = None
    source_hash: Any = None
    verifier_version: Any = None
    verification_report: Any = None


def _get(obj: Any, name: str) -> Any:
    """Dual dict-or-attribute access; an absent field reads as None."""
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def to_json(value: Any) -> Any:
    """Convert a value to one `json.dumps` accepts (json-values.md)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): to_json(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [to_json(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(item) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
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
            name: to_json(attr)
            for name, attr in vars(value).items()
            if not name.startswith("_") and not callable(attr)
        }
    return repr(value)


def _slug(component_id: str) -> str:
    return component_id.removeprefix("comp-")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def code_files(component_id: str, repo_root: Path) -> dict[str, str]:
    """Hash every code and generated-test file of the component."""
    root = Path(repo_root)
    slug = _slug(component_id)
    result: dict[str, str] = {}
    for base in (root / "gen" / slug, root / "verification" / slug / "generated-test"):
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [
                d for d in dirnames if d != "__pycache__" and not d.startswith(".")
            ]
            for name in filenames:
                if name.startswith("."):
                    continue
                path = Path(dirpath) / name
                key = path.relative_to(root).as_posix()
                result[key] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(sorted(result.items()))


def _depends_on(slug: str, root: Path) -> list:
    path = root / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return []
    lines = text.splitlines()
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
    else:
        return []
    data = yaml.safe_load("\n".join(lines[1:end])) or {}
    return sorted(set(data.get("depends_on") or []))


def _attempt_entry(entry: Any) -> dict:
    return {
        "number": to_json(_get(entry, "number")),
        "outcome": to_json(_get(entry, "outcome")),
        "retry_feedback": to_json(_get(entry, "retry_feedback")),
        "error_category": to_json(_get(entry, "error_category")),
        "failed_requirements": to_json(_get(entry, "failed_requirements")),
        "transcript_sha256": to_json(_get(entry, "transcript_sha256")),
    }


def write_provenance(component_id: str, inputs: Any, repo_root: Path) -> None:
    """Assemble the provenance manifest and write it to both locations."""
    root = Path(repo_root)
    input_component_id = _get(inputs, "component_id")
    generation_result = _get(inputs, "generation_result")
    verification_report = _get(inputs, "verification_report")
    license_scan_result = _get(inputs, "license_scan_result")
    secret_scan_result = _get(inputs, "secret_scan_result")
    provenance_hit = _get(inputs, "provenance_hit")
    attempts = _get(inputs, "attempts")
    attempt_history = _get(inputs, "attempt_history")
    gate_versions = _get(inputs, "gate_versions")
    spec_bundle_parts = _get(inputs, "spec_bundle_parts")

    required = {
        "component_id": input_component_id,
        "generation_result": generation_result,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": provenance_hit,
        "attempts": attempts,
        "gate_versions": gate_versions,
    }
    for name, value in required.items():
        if value is None:
            raise MissingInputError(f"{name} is missing")
    if verification_report is None and _get(generation_result, "files"):
        raise MissingInputError(
            "verification_report is missing for a non-empty generation"
        )

    mode = _get(generation_result, "mode")
    manifest = {
        "spec_bundle_hash": to_json(_get(generation_result, "spec_bundle_hash")),
        "spec_bundle_parts": to_json(spec_bundle_parts),
        "model_pin": to_json(_get(generation_result, "model")),
        "prompt_version": to_json(_get(generation_result, "prompt_version")),
        "retry_feedback": to_json(_get(generation_result, "retry_feedback")),
        "generation": {
            "mode": "single" if mode is None else to_json(mode),
            "generator_version": to_json(_get(gate_versions, "generator")),
            "transcript_sha256": to_json(_get(generation_result, "transcript_sha256")),
            "turns": to_json(_get(generation_result, "turns")),
            "tool_calls": to_json(_get(generation_result, "tool_calls")),
            "isolation": to_json(_get(generation_result, "isolation")),
        },
        "attempts": to_json(attempts),
        "attempt_history": [_attempt_entry(e) for e in (attempt_history or [])],
        "pipeline_version": PIPELINE_VERSION,
        "gate_versions": to_json(gate_versions),
        "provenance_hit": to_json(provenance_hit),
        "generated_at": _now(),
        "verification_run_id": f"{_slug(input_component_id)}-attempt-{attempts}",
        "verification_report": to_json(verification_report),
        "license_scan": to_json(license_scan_result),
        "secret_scan": to_json(secret_scan_result),
        "assets": to_json(_get(verification_report, "assets") or []),
        "drivers": to_json(_get(verification_report, "drivers") or []),
        "code_files": {},
        "depends_on": [],
    }

    slug = _slug(component_id)
    manifest["depends_on"] = to_json(_depends_on(slug, root))
    gen_dir = root / "gen" / slug
    ver_dir = root / "verification" / slug
    gen_dir.mkdir(parents=True, exist_ok=True)
    ver_dir.mkdir(parents=True, exist_ok=True)
    manifest["code_files"] = code_files(component_id, root)
    content = json.dumps(manifest, indent=2) + "\n"
    (gen_dir / ".provenance.json").write_text(content, encoding="utf-8")
    (ver_dir / ".provenance.json").write_text(content, encoding="utf-8")


def _matches(pattern: str, value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def write_sealed_provenance(component_id: str, inputs: Any, repo_root: Path) -> None:
    """Validate sealed inputs and write `<source_path>/.sealed-provenance.json`."""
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
            raise InvalidSealedInputError(f"{name} is missing")
    if component_id != fields["component_id"]:
        raise InvalidSealedInputError("component_id does not match inputs")

    report = fields["verification_report"]
    criteria = _get(report, "criteria")
    if not isinstance(criteria, (list, tuple)) or not criteria:
        raise InvalidSealedInputError("verification_report has no criteria")
    results = [_get(entry, "result") for entry in criteria]
    for result in results:
        if result not in ("pass", "fail", "skipped"):
            raise InvalidSealedInputError(f"invalid criterion result: {result!r}")
    overall = _get(report, "overall")
    if overall not in ("pass", "fail"):
        raise InvalidSealedInputError(f"invalid overall: {overall!r}")

    characterization = {
        "overall": overall,
        "criteria_passed": sum(1 for r in results if r == "pass"),
        "criteria_total": len(results),
    }
    manifest = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": to_json(fields["component_id"]),
        "owners": to_json(fields["owners"]),
        "source_path": to_json(fields["source_path"]),
        "source_hash": to_json(fields["source_hash"]),
        "verifier_version": to_json(fields["verifier_version"]),
        "characterization": characterization,
        "written_at": _now(),
    }
    _validate_sealed(manifest)

    target_dir = Path(repo_root) / manifest["source_path"]
    target_dir.mkdir(parents=True, exist_ok=True)
    content = json.dumps(manifest, indent=2) + "\n"
    (target_dir / ".sealed-provenance.json").write_text(content, encoding="utf-8")


def _validate_sealed(manifest: dict) -> None:
    if not _matches(_COMPONENT_ID_RE, manifest["component_id"]):
        raise InvalidSealedInputError("invalid component_id")
    owners = manifest["owners"]
    if not isinstance(owners, list) or not owners:
        raise InvalidSealedInputError("owners must be a non-empty list")
    for owner in owners:
        if not _matches(_OWNER_RE, owner):
            raise InvalidSealedInputError(f"invalid owner: {owner!r}")
    source_path = manifest["source_path"]
    if not _matches(_SOURCE_PATH_RE, source_path):
        raise InvalidSealedInputError("invalid source_path")
    if source_path.split("/")[0] == "gen":
        raise InvalidSealedInputError("source_path must not be under gen/")
    if not _matches(_SOURCE_HASH_RE, manifest["source_hash"]):
        raise InvalidSealedInputError("invalid source_hash")
    if not _matches(_VERIFIER_VERSION_RE, manifest["verifier_version"]):
        raise InvalidSealedInputError("invalid verifier_version")
    char = manifest["characterization"]
    passed = char["criteria_passed"]
    total = char["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        raise InvalidSealedInputError("invalid characterization counts")
    if char["overall"] == "pass" and (total < 1 or passed != total):
        raise InvalidSealedInputError("overall pass with failing criteria")


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:2] != ["provenance", "write"]:
        return _usage_error("expected 'provenance write'")
    rest = argv[2:]
    positionals: list[str] = []
    repo_root = "."
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--repo-root="):
            repo_root = token[len("--repo-root="):]
        elif token == "--repo-root":
            if i + 1 >= len(rest):
                return _usage_error("--repo-root needs a value")
            repo_root = rest[i + 1]
            i += 1
        elif token.startswith("--"):
            return _usage_error(f"unrecognized argument: {token}")
        else:
            positionals.append(token)
        i += 1
    if len(positionals) != 1:
        return _usage_error("expected exactly one <component-id>")
    try:
        inputs = json.loads(sys.stdin.read())
    except json.JSONDecodeError:
        return _usage_error("stdin is not valid JSON")
    try:
        write_provenance(positionals[0], inputs, Path(repo_root))
    except MissingInputError as exc:
        print(f"missing input: {exc}", file=sys.stderr)
        return 1
    return 0
