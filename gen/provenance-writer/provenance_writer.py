"""Provenance writer: assembles `.provenance.json` from the gate components'
own reported outputs and writes it to both required locations, and writes a
sealed component's `.sealed-provenance.json`."""

import dataclasses
import datetime
import enum
import json
import math
import pathlib
import re
import sys
from collections.abc import Mapping
from pathlib import Path

PIPELINE_VERSION = "v1"

USAGE = "usage: hotdocs provenance write <component-id> [--repo-root=<dir>]"

_GENERATION_KEYS = ("transcript_sha256", "turns", "tool_calls", "isolation")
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


class MissingInputError(Exception):
    """A required upstream result was absent."""


class InvalidSealedInputError(Exception):
    """The sealed inputs would not yield a valid sealed provenance manifest."""


@dataclasses.dataclass
class ProvenanceInputs:
    component_id: str = None
    generation_result: object = None
    verification_report: object = None
    license_scan_result: object = None
    secret_scan_result: object = None
    provenance_hit: bool = None
    attempts: int = None
    attempt_history: list = None
    gate_versions: dict = None
    spec_bundle_parts: dict = None


@dataclasses.dataclass
class SealedProvenanceInputs:
    component_id: str = None
    owners: list = None
    source_path: str = None
    source_hash: str = None
    verifier_version: str = None
    verification_report: object = None


def _get(obj, name):
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def to_json(value):
    """Convert `value` to a value `json.dumps` accepts (json-values.md)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): to_json(v) for k, v in value.items()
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
        return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "__dict__"):
        return {
            k: to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(component_id):
    return component_id.removeprefix("comp-")


def write_provenance(component_id, inputs, repo_root):
    values = {name: _get(inputs, name) for name in _REQUIRED_INPUTS}
    for name in _REQUIRED_INPUTS:
        if values[name] is None:
            raise MissingInputError(f"missing required input: {name}")
    generation_result = values["generation_result"]
    verification_report = _get(inputs, "verification_report")
    if verification_report is None and _get(generation_result, "files"):
        raise MissingInputError("missing required input: verification_report")

    gate_versions = values["gate_versions"]
    attempts = values["attempts"]
    mode = _get(generation_result, "mode")
    generation = {
        "mode": "single" if mode is None else mode,
        "generator_version": _get(gate_versions, "generator"),
    }
    for key in _GENERATION_KEYS:
        generation[key] = _get(generation_result, key)

    history = _get(inputs, "attempt_history") or []
    attempt_history = [{key: _get(entry, key) for key in _ATTEMPT_KEYS} for entry in history]

    manifest = {
        "spec_bundle_hash": _get(generation_result, "spec_bundle_hash"),
        "spec_bundle_parts": _get(inputs, "spec_bundle_parts"),
        "model_pin": _get(generation_result, "model"),
        "prompt_version": _get(generation_result, "prompt_version"),
        "retry_feedback": _get(generation_result, "retry_feedback"),
        "generation": generation,
        "attempts": attempts,
        "attempt_history": attempt_history,
        "pipeline_version": PIPELINE_VERSION,
        "gate_versions": gate_versions,
        "provenance_hit": values["provenance_hit"],
        "generated_at": _now(),
        "verification_run_id": f"{_slug(values['component_id'])}-attempt-{attempts}",
        "verification_report": verification_report,
        "license_scan": values["license_scan_result"],
        "secret_scan": values["secret_scan_result"],
        "assets": _get(verification_report, "assets") or [],
        "drivers": _get(verification_report, "drivers") or [],
    }
    text = json.dumps(to_json(manifest), indent=2) + "\n"
    slug = _slug(component_id)
    for top in ("gen", "verification"):
        directory = Path(repo_root) / top / slug
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ".provenance.json").write_text(text, encoding="utf-8")


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def write_sealed_provenance(component_id, inputs, repo_root):
    values = {name: _get(inputs, name) for name in _SEALED_INPUTS}
    for name in _SEALED_INPUTS:
        if values[name] is None:
            raise InvalidSealedInputError(f"missing input: {name}")
    if component_id != values["component_id"]:
        raise InvalidSealedInputError("component_id does not match inputs.component_id")

    report = values["verification_report"]
    criteria = _get(report, "criteria")
    if not isinstance(criteria, (list, tuple)):
        raise InvalidSealedInputError("verification_report has no criteria")
    results = [_get(entry, "result") for entry in criteria]
    for result in results:
        if result not in ("pass", "fail", "skipped"):
            raise InvalidSealedInputError(f"invalid criterion result: {result!r}")
    overall = _get(report, "overall")
    if overall not in ("pass", "fail"):
        raise InvalidSealedInputError(f"invalid overall: {overall!r}")
    criteria_total = len(results)
    criteria_passed = results.count("pass")
    if overall == "pass" and (criteria_total < 1 or criteria_passed != criteria_total):
        raise InvalidSealedInputError("overall pass needs every criterion to pass")

    if not _matches(_COMPONENT_ID_RE, component_id):
        raise InvalidSealedInputError("invalid component_id")
    owners = values["owners"]
    if not isinstance(owners, (list, tuple)) or not owners:
        raise InvalidSealedInputError("owners must be a non-empty list")
    for owner in owners:
        if not _matches(_OWNER_RE, owner):
            raise InvalidSealedInputError(f"invalid owner: {owner!r}")
    source_path = values["source_path"]
    if not _matches(_SOURCE_PATH_RE, source_path) or source_path.split("/")[0] == "gen":
        raise InvalidSealedInputError("invalid source_path")
    if not _matches(_SOURCE_HASH_RE, values["source_hash"]):
        raise InvalidSealedInputError("invalid source_hash")
    if not _matches(_VERIFIER_VERSION_RE, values["verifier_version"]):
        raise InvalidSealedInputError("invalid verifier_version")

    manifest = {
        "kind": "sealed-provenance",
        "version": 1,
        "component_id": component_id,
        "owners": owners,
        "source_path": source_path,
        "source_hash": values["source_hash"],
        "verifier_version": values["verifier_version"],
        "characterization": {
            "overall": overall,
            "criteria_passed": criteria_passed,
            "criteria_total": criteria_total,
        },
        "written_at": _now(),
    }
    text = json.dumps(to_json(manifest), indent=2) + "\n"
    directory = Path(repo_root) / source_path
    directory.mkdir(parents=True, exist_ok=True)
    (directory / ".sealed-provenance.json").write_text(text, encoding="utf-8")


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
    positionals = []
    repo_root = "."
    rest = argv[2:]
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--repo-root="):
            repo_root = token[len("--repo-root="):]
        elif token == "--repo-root":
            if i + 1 >= len(rest):
                return _usage_error("--repo-root needs a value")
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
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
