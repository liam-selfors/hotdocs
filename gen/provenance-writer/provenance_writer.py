"""Provenance writer: assembles and writes `.provenance.json` and
`.sealed-provenance.json` from other components' already-produced results."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
import re
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path, PurePath
from typing import Any

import yaml

PIPELINE_VERSION = "v1"

USAGE = "usage: hotdocs provenance write <component-id> [--repo-root=<dir>]"

_ATTEMPT_KEYS = (
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
)

_REQUIRED_INPUTS = (
    "component_id",
    "generation_result",
    "license_scan_result",
    "secret_scan_result",
    "provenance_hit",
    "attempts",
    "gate_versions",
)

_SEALED_INPUTS = (
    "component_id",
    "owners",
    "source_path",
    "source_hash",
    "verifier_version",
    "verification_report",
)

_COMPONENT_ID_RE = r"comp-[a-z0-9]+(-[a-z0-9]+)*"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_SOURCE_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_VERSION_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"
_WRITTEN_AT_RE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"


class MissingInputError(Exception):
    """A required upstream result was absent."""


class InvalidSealedInputError(Exception):
    """The sealed inputs would not yield a valid sealed provenance manifest."""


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
    indirect_code: Any = None
    testing_hash: Any = None


@dataclasses.dataclass
class SealedProvenanceInputs:
    component_id: Any = None
    owners: Any = None
    source_path: Any = None
    source_hash: Any = None
    verifier_version: Any = None
    verification_report: Any = None


def _get(obj, name):
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def to_json(value):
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
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(v) for v in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, Enum):
        return to_json(value.value)
    if callable(getattr(value, "to_dict", None)):
        return to_json(value.to_dict())
    if dataclasses.is_dataclass(value):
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


def _slug(component_id):
    return component_id.removeprefix("comp-")


def code_files(component_id, repo_root):
    root = Path(repo_root)
    slug = _slug(component_id)
    found = {}
    for base in (root / "gen" / slug, root / "verification" / slug / "generated-test"):
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [
                d for d in dirnames if d != "__pycache__" and not d.startswith(".")
            ]
            for name in filenames:
                if name.startswith("."):
                    continue
                path = Path(dirpath) / name
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                found[path.relative_to(root).as_posix()] = "sha256:" + digest
    return dict(sorted(found.items()))


def _depends_on(repo_root, slug):
    path = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---[ \t]*\n(.*?)^---[ \t]*$", text, re.S | re.M)
    if match is None:
        return []
    meta = yaml.safe_load(match.group(1))
    if not isinstance(meta, dict):
        return []
    return sorted(set(meta.get("depends_on") or []))


def write_provenance(component_id, inputs, repo_root):
    root = Path(repo_root)
    for name in _REQUIRED_INPUTS:
        if _get(inputs, name) is None:
            raise MissingInputError(f"required input {name} is missing")
    generation_result = _get(inputs, "generation_result")
    report = _get(inputs, "verification_report")
    if report is None and _get(generation_result, "files"):
        raise MissingInputError(
            "verification_report is missing for a generation that produced files"
        )

    gate_versions = _get(inputs, "gate_versions")
    attempts = _get(inputs, "attempts")
    mode = _get(generation_result, "mode")
    input_slug = _slug(_get(inputs, "component_id"))

    manifest = {
        "spec_bundle_hash": _get(generation_result, "spec_bundle_hash"),
        "spec_bundle_parts": _get(inputs, "spec_bundle_parts"),
        "model_pin": _get(generation_result, "model"),
        "prompt_version": _get(generation_result, "prompt_version"),
        "retry_feedback": _get(generation_result, "retry_feedback"),
        "generation": {
            "mode": "single" if mode is None else mode,
            "generator_version": _get(gate_versions, "generator"),
            "transcript_sha256": _get(generation_result, "transcript_sha256"),
            "turns": _get(generation_result, "turns"),
            "tool_calls": _get(generation_result, "tool_calls"),
            "isolation": _get(generation_result, "isolation"),
        },
        "attempts": attempts,
        "attempt_history": [
            {key: _get(entry, key) for key in _ATTEMPT_KEYS}
            for entry in (_get(inputs, "attempt_history") or [])
        ],
        "pipeline_version": PIPELINE_VERSION,
        "gate_versions": gate_versions,
        "provenance_hit": _get(inputs, "provenance_hit"),
        "generated_at": _now(),
        "verification_run_id": f"{input_slug}-attempt-{attempts}",
        "verification_report": report,
        "license_scan": _get(inputs, "license_scan_result"),
        "secret_scan": _get(inputs, "secret_scan_result"),
        "assets": _get(report, "assets") or [],
        "drivers": _get(report, "drivers") or [],
        "code_files": None,
        "depends_on": _depends_on(root, _slug(component_id)),
        "indirect_code": _get(inputs, "indirect_code"),
        "testing_hash": _get(inputs, "testing_hash"),
    }

    slug = _slug(component_id)
    gen_dir = root / "gen" / slug
    verification_dir = root / "verification" / slug
    manifest["code_files"] = code_files(component_id, root)
    data = (json.dumps(to_json(manifest), indent=2) + "\n").encode("utf-8")
    gen_dir.mkdir(parents=True, exist_ok=True)
    verification_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / ".provenance.json").write_bytes(data)
    (verification_dir / ".provenance.json").write_bytes(data)


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_sealed(manifest):
    owners = manifest["owners"]
    characterization = manifest["characterization"]
    overall = characterization["overall"]
    passed = characterization["criteria_passed"]
    total = characterization["criteria_total"]
    source_path = manifest["source_path"]
    return all(
        (
            _matches(_COMPONENT_ID_RE, manifest["component_id"]),
            isinstance(owners, list)
            and len(owners) > 0
            and all(_matches(_OWNER_RE, owner) for owner in owners),
            _matches(_SOURCE_PATH_RE, source_path)
            and source_path.split("/")[0] != "gen",
            _matches(_SOURCE_HASH_RE, manifest["source_hash"]),
            _matches(_VERIFIER_VERSION_RE, manifest["verifier_version"]),
            overall in ("pass", "fail"),
            _is_int(passed) and _is_int(total) and 0 <= passed <= total,
            overall != "pass" or (total >= 1 and passed == total),
            _matches(_WRITTEN_AT_RE, manifest["written_at"]),
        )
    )


def write_sealed_provenance(component_id, inputs, repo_root):
    values = {name: _get(inputs, name) for name in _SEALED_INPUTS}
    if any(value is None for value in values.values()):
        raise InvalidSealedInputError("a sealed provenance input is missing")
    if component_id != values["component_id"]:
        raise InvalidSealedInputError(
            "component_id does not match inputs.component_id"
        )
    report = values["verification_report"]
    criteria = _get(report, "criteria")
    if not isinstance(criteria, (list, tuple)) or len(criteria) == 0:
        raise InvalidSealedInputError("verification_report has no criteria")
    results = [_get(entry, "result") for entry in criteria]
    if any(result not in ("pass", "fail", "skipped") for result in results):
        raise InvalidSealedInputError(
            "a criterion result is not pass, fail or skipped"
        )
    overall = _get(report, "overall")
    if overall not in ("pass", "fail"):
        raise InvalidSealedInputError("verification_report overall is not pass or fail")

    manifest = to_json(
        {
            "kind": "sealed-provenance",
            "version": 1,
            "component_id": values["component_id"],
            "owners": values["owners"],
            "source_path": values["source_path"],
            "source_hash": values["source_hash"],
            "verifier_version": values["verifier_version"],
            "characterization": {
                "overall": overall,
                "criteria_passed": sum(1 for result in results if result == "pass"),
                "criteria_total": len(results),
            },
            "written_at": _now(),
        }
    )
    if not _valid_sealed(manifest):
        raise InvalidSealedInputError("inputs do not yield a valid sealed manifest")

    target_dir = Path(repo_root) / manifest["source_path"]
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / ".sealed-provenance.json").write_bytes(
        (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    )


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:2] != ["provenance", "write"]:
        return _usage_error("expected 'provenance write'")
    rest = args[2:]
    positionals = []
    repo_root = "."
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--repo-root="):
            repo_root = token.split("=", 1)[1]
        elif token == "--repo-root":
            if i + 1 >= len(rest):
                return _usage_error("--repo-root needs a value")
            i += 1
            repo_root = rest[i]
        elif token.startswith("--"):
            return _usage_error(f"unknown argument {token}")
        else:
            positionals.append(token)
        i += 1
    if len(positionals) != 1:
        return _usage_error("expected exactly one <component-id>")
    try:
        data = json.loads(sys.stdin.read())
    except json.JSONDecodeError:
        return _usage_error("malformed JSON on stdin")
    try:
        write_provenance(positionals[0], data, Path(repo_root))
    except MissingInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
