"""Provenance writer: assembles `.provenance.json` from every other gate
component's own reported output and writes it to both required locations,
and writes a sealed component's `.sealed-provenance.json`."""

import collections.abc
import dataclasses
import datetime
import enum
import hashlib
import json
import math
import os
import pathlib
import re
import sys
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


_INPUT_FIELDS = (
    "component_id",
    "generation_result",
    "verification_report",
    "license_scan_result",
    "secret_scan_result",
    "provenance_hit",
    "attempts",
    "attempt_history",
    "gate_versions",
    "spec_bundle_parts",
)

_REQUIRED_FIELDS = (
    "component_id",
    "generation_result",
    "license_scan_result",
    "secret_scan_result",
    "provenance_hit",
    "attempts",
    "gate_versions",
)

_ATTEMPT_KEYS = (
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "failed_requirements",
    "transcript_sha256",
)

_SEALED_FIELDS = (
    "component_id",
    "owners",
    "source_path",
    "source_hash",
    "verifier_version",
    "verification_report",
)

_CRITERION_RESULTS = ("pass", "fail", "skipped")

_COMPONENT_ID_RE = r"^comp-[a-z0-9]+(-[a-z0-9]+)*$"
_OWNER_RE = r"^[a-z0-9]+(-[a-z0-9]+)*$"
_SOURCE_PATH_RE = r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?$"
_SOURCE_HASH_RE = r"^sha256:[0-9a-f]{64}$"
_VERIFIER_VERSION_RE = r"^verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+$"


def to_json(value):
    """Convert `value` to a value `json.dumps` accepts (json-values.md)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, collections.abc.Mapping):
        return {
            (key if isinstance(key, str) else str(key)): to_json(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [to_json(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(item) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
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
            field.name: to_json(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            name: to_json(item)
            for name, item in vars(value).items()
            if not name.startswith("_") and not callable(item)
        }
    return repr(value)


def _get(obj, name):
    """Dual dict-or-attribute access; absent reads as None."""
    if isinstance(obj, collections.abc.Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def code_files(component_id, repo_root):
    """Map each code and test file of the component to its sha256."""
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    result = {}
    tops = (repo_root / "gen" / slug, repo_root / "verification" / slug / "generated-test")
    for top in tops:
        for dirpath, dirnames, filenames in os.walk(top):
            dirnames[:] = [
                name for name in dirnames
                if name != "__pycache__" and not name.startswith(".")
            ]
            for name in filenames:
                if name.startswith("."):
                    continue
                path = Path(dirpath) / name
                rel = path.relative_to(repo_root).as_posix()
                result[rel] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(sorted(result.items()))


def write_provenance(component_id, inputs, repo_root):
    """Assemble the provenance manifest from `inputs` and write both copies."""
    repo_root = Path(repo_root)
    values = {name: _get(inputs, name) for name in _INPUT_FIELDS}
    for name in _REQUIRED_FIELDS:
        if values[name] is None:
            raise MissingInputError(f"missing required input: {name}")
    generation_result = values["generation_result"]
    report = values["verification_report"]
    if report is None and _get(generation_result, "files"):
        raise MissingInputError(
            "missing required input: verification_report "
            "(generation_result.files is non-empty)"
        )

    gate_versions = to_json(values["gate_versions"])
    mode = _get(generation_result, "mode")
    generation = {
        "mode": "single" if mode is None else to_json(mode),
        "generator_version": to_json(_get(gate_versions, "generator")),
        "transcript_sha256": to_json(_get(generation_result, "transcript_sha256")),
        "turns": to_json(_get(generation_result, "turns")),
        "tool_calls": to_json(_get(generation_result, "tool_calls")),
        "isolation": to_json(_get(generation_result, "isolation")),
    }

    history = values["attempt_history"]
    attempt_history = [
        {key: to_json(_get(entry, key)) for key in _ATTEMPT_KEYS}
        for entry in ([] if history is None else history)
    ]

    report_json = to_json(report)
    assets = _get(report_json, "assets")
    drivers = _get(report_json, "drivers")
    attempts = to_json(values["attempts"])

    manifest = {
        "spec_bundle_hash": to_json(_get(generation_result, "spec_bundle_hash")),
        "spec_bundle_parts": to_json(values["spec_bundle_parts"]),
        "model_pin": to_json(_get(generation_result, "model")),
        "prompt_version": to_json(_get(generation_result, "prompt_version")),
        "retry_feedback": to_json(_get(generation_result, "retry_feedback")),
        "generation": generation,
        "attempts": attempts,
        "attempt_history": attempt_history,
        "pipeline_version": PIPELINE_VERSION,
        "gate_versions": gate_versions,
        "provenance_hit": to_json(values["provenance_hit"]),
        "generated_at": _now(),
        "verification_run_id": f"{_slug(values['component_id'])}-attempt-{attempts}",
        "verification_report": report_json,
        "license_scan": to_json(values["license_scan_result"]),
        "secret_scan": to_json(values["secret_scan_result"]),
        "assets": [] if assets is None else assets,
        "drivers": [] if drivers is None else drivers,
    }

    slug = _slug(component_id)
    gen_dir = repo_root / "gen" / slug
    verification_dir = repo_root / "verification" / slug
    manifest["code_files"] = code_files(component_id, repo_root)
    text = json.dumps(manifest, indent=2) + "\n"
    for directory in (gen_dir, verification_dir):
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ".provenance.json").write_text(text, encoding="utf-8")


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _sealed_error(manifest):
    """Return why `manifest` is not a valid sealed manifest, or None."""
    owners = manifest["owners"]
    source_path = manifest["source_path"]
    if not _matches(_COMPONENT_ID_RE, manifest["component_id"]):
        return "invalid component_id"
    if not isinstance(owners, list) or not owners:
        return "owners must be a non-empty list"
    if not all(_matches(_OWNER_RE, owner) for owner in owners):
        return "invalid owners entry"
    if not _matches(_SOURCE_PATH_RE, source_path) or source_path.split("/")[0] == "gen":
        return "invalid source_path"
    if not _matches(_SOURCE_HASH_RE, manifest["source_hash"]):
        return "invalid source_hash"
    if not _matches(_VERIFIER_VERSION_RE, manifest["verifier_version"]):
        return "invalid verifier_version"
    return None


def write_sealed_provenance(component_id, inputs, repo_root):
    """Validate the sealed inputs and write `<source_path>/.sealed-provenance.json`."""
    repo_root = Path(repo_root)
    values = {name: _get(inputs, name) for name in _SEALED_FIELDS}
    for name, value in values.items():
        if value is None:
            raise InvalidSealedInputError(f"missing input: {name}")
    if values["component_id"] != component_id:
        raise InvalidSealedInputError("component_id differs from inputs.component_id")

    report = to_json(values["verification_report"])
    criteria = _get(report, "criteria")
    if not isinstance(criteria, list) or not criteria:
        raise InvalidSealedInputError("verification_report has no criteria")
    results = [_get(entry, "result") for entry in criteria]
    if any(result not in _CRITERION_RESULTS for result in results):
        raise InvalidSealedInputError("criterion result is not pass, fail or skipped")
    overall = _get(report, "overall")
    if overall not in ("pass", "fail"):
        raise InvalidSealedInputError("verification_report overall is not pass or fail")
    passed = results.count("pass")
    total = len(results)
    if overall == "pass" and passed != total:
        raise InvalidSealedInputError("overall pass with criteria not all passing")

    manifest = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": to_json(values["component_id"]),
        "owners": to_json(values["owners"]),
        "source_path": to_json(values["source_path"]),
        "source_hash": to_json(values["source_hash"]),
        "verifier_version": to_json(values["verifier_version"]),
        "characterization": {
            "overall": overall,
            "criteria_passed": passed,
            "criteria_total": total,
        },
        "written_at": _now(),
    }
    error = _sealed_error(manifest)
    if error is not None:
        raise InvalidSealedInputError(error)

    directory = repo_root / manifest["source_path"]
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ".sealed-provenance.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:2] != ["provenance", "write"]:
        return _usage_error("expected 'provenance write'")
    rest = argv[2:]
    positionals = []
    repo_root = "."
    index = 0
    while index < len(rest):
        token = rest[index]
        if token.startswith("--repo-root="):
            repo_root = token[len("--repo-root="):]
        elif token == "--repo-root":
            if index + 1 >= len(rest):
                return _usage_error("--repo-root needs a value")
            index += 1
            repo_root = rest[index]
        elif token.startswith("--"):
            return _usage_error(f"unknown argument: {token}")
        else:
            positionals.append(token)
        index += 1
    if not positionals:
        return _usage_error("missing <component-id>")
    if len(positionals) > 1:
        return _usage_error(f"unexpected argument: {positionals[1]}")
    try:
        inputs = json.loads(sys.stdin.read())
    except ValueError:
        return _usage_error("stdin is not valid JSON")
    try:
        write_provenance(positionals[0], inputs, Path(repo_root))
    except MissingInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
