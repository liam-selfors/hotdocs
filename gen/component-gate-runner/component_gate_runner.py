"""Component Gate Runner: runs one component through its gauntlet.

Provenance check, generation on a miss, verification, compliance scanning
and provenance write, giving one ``ComponentPipelineResult``; and the
``hotdocs generate`` command line.
"""

from __future__ import annotations

import dataclasses
import enum
import importlib.util
import itertools
import json
import math
import re
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePath

USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--repo-root=<dir>] "
    "[--format=json|text]"
)

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
)

_BLOCK_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}

_VALUE_FLAGS = (
    "--model",
    "--seed",
    "--retry-feedback",
    "--reauthor",
    "--max-attempts",
    "--mode",
    "--repo-root",
    "--format",
)

_LOAD_COUNTER = itertools.count()


# ---------------------------------------------------------------------------
# helpers


def _get(obj, name):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root():
    here = Path(__file__).resolve().parent
    for directory in (here, *here.parents):
        if directory.name == "gen":
            return directory.parent
    return None


def _load(slug, repo_root):
    module = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module}.py"
    name = f"_component_gate_runner_dep_{module}_{next(_LOAD_COUNTER)}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class _Deps:
    """Loads each dependency afresh per run, only when first needed."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._mods = {}

    def __call__(self, slug):
        if slug not in self._mods:
            self._mods[slug] = _load(slug, self._repo_root)
        return self._mods[slug]


def _result(component_id, *, provenance_hit=False, reverified=False,
            blocked=False, block_reason=None, model_call_error=None,
            surface_report=None, verification=None, attempts=None,
            license_scan=None, secret_scan=None):
    return {
        "component_id": component_id,
        "provenance_hit": provenance_hit,
        "reverified": reverified,
        "blocked": blocked,
        "block_reason": block_reason,
        "model_call_error": model_call_error,
        "surface_report": surface_report,
        "verification": verification,
        "attempts": attempts if attempts is not None else [],
        "license_scan": license_scan,
        "secret_scan": secret_scan,
    }


def _verification_block_reason(report):
    failed = [c for c in (_get(report, "criteria") or ()) if _get(c, "result") == "fail"]
    if failed and all(_get(c, "failure_origin") == "test" for c in failed):
        return "test_authoring_failed"
    return "verification_failed"


# ---------------------------------------------------------------------------
# library


def run_component_gates(
    component_id: str, repo_root: Path, model: str, seed: int = 0,
    llm_backend=None, retry_feedback: list[str] | None = None, *,
    max_attempts: int = 3, mode: str = "single", allow_unisolated_exec: bool = False,
    reauthor: list[str] | None = None,
):
    deps = _Deps(repo_root)
    checker = deps("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)

    if sealed_key is not None:
        owners = _get(sealed_key, "owners")
        source_path = _get(sealed_key, "source_path")
        source_hash = _get(sealed_key, "source_hash")
        verifier_version = _get(sealed_key, "verifier_version")
        test_author, judge = deps("generation-loop").make_closures(
            model, seed, repo_root, llm_backend)
        report = deps("verifier-orchestrator").verify(
            component_id, repo_root, judge=judge, test_author=test_author)
        license_scan = deps("license-scanner").scan(component_id, repo_root)
        secret_scan = deps("secret-scanner").scan(repo_root)
        inputs = {
            "component_id": component_id,
            "owners": owners,
            "source_path": source_path,
            "source_hash": source_hash,
            "verifier_version": verifier_version,
            "verification_report": report,
        }
        deps("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)
        failed = _get(report, "overall") == "fail"
        return _result(
            component_id,
            blocked=failed,
            block_reason="verification_failed" if failed else None,
            verification=report,
            license_scan=license_scan,
            secret_scan=secret_scan,
        )

    key = checker.current_provenance_key(component_id, repo_root)
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)

    hit_report = _get(check, "verification_report")
    hit_license = _get(check, "license_scan")
    if (_get(check, "hit") and _get(hit_report, "overall") == "pass"
            and _get(hit_license, "blocked") is not True):
        return _result(
            component_id,
            provenance_hit=True,
            verification=hit_report,
            license_scan=hit_license,
            secret_scan=_get(check, "secret_scan"),
        )

    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id
    for criterion_id in reauthor or ():
        test_file = (Path(repo_root) / "verification" / slug / "generated-test"
                     / f"test_{criterion_id.lower().replace('-', '_')}.py")
        if test_file.exists():
            test_file.unlink()

    if _get(check, "reason") in _REVERIFY_REASONS:
        test_author, judge = deps("generation-loop").make_closures(
            model, seed, repo_root, llm_backend)
        report = deps("verifier-orchestrator").verify(
            component_id, repo_root, judge=judge, test_author=test_author)
        license_scan = deps("license-scanner").scan(component_id, repo_root)
        secret_scan = deps("secret-scanner").scan(repo_root)
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            manifest_path = Path(repo_root) / "gen" / slug / ".provenance.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            generation_result = {
                "files": {},
                "spec_bundle_hash": spec_bundle_hash,
                "model": manifest["model_pin"],
                "prompt_version": manifest["prompt_version"],
                "retry_feedback": manifest["retry_feedback"],
            }
            for field, value in manifest["generation"].items():
                if field != "generator_version":
                    generation_result[field] = value
            inputs = {
                "component_id": component_id,
                "generation_result": generation_result,
                "verification_report": report,
                "license_scan_result": license_scan,
                "secret_scan_result": secret_scan,
                "provenance_hit": False,
                "attempts": manifest["attempts"],
                "attempt_history": manifest["attempt_history"],
                "gate_versions": gate_versions,
                "spec_bundle_parts": spec_bundle_parts,
            }
            deps("provenance-writer").write_provenance(component_id, inputs, repo_root)
            return _result(
                component_id,
                reverified=True,
                verification=report,
                license_scan=license_scan,
                secret_scan=secret_scan,
            )

    bundle = deps("spec-bundle-assembler").assemble(
        component_id, repo_root=repo_root, mode="cold")

    def on_attempt(attempt, generation_result, verification_report):
        try:
            deps("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report,
                spec_bundle_hash, repo_root)
        except Exception:
            pass

    loop = deps("generation-loop").run_attempts(
        component_id, bundle, repo_root, model,
        mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback,
        seed=seed, llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt,
    )
    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)

    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    verification_report = _get(loop, "verification_report")

    if _get(generation_result, "files") and verification_report is not None:
        attempts_dir = Path(repo_root) / ".hotdocs" / "attempts" / component_id
        count = len(list(attempts_dir.iterdir())) if attempts_dir.is_dir() else 0
        inputs = {
            "component_id": component_id,
            "generation_result": generation_result,
            "verification_report": verification_report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": count,
            "attempt_history": attempts,
            "gate_versions": gate_versions,
            "spec_bundle_parts": spec_bundle_parts,
        }
        deps("provenance-writer").write_provenance(component_id, inputs, repo_root)

    block_reason = None
    model_call_error = None
    if not _get(loop, "passed"):
        outcome = _get(attempts[-1], "outcome")
        if outcome == "verification_failed":
            block_reason = _verification_block_reason(verification_report)
        else:
            block_reason = _BLOCK_REASONS[outcome]
        if block_reason == "model_call_error":
            model_call_error = _get(generation_result, "model_call_error")

    return _result(
        component_id,
        blocked=block_reason is not None,
        block_reason=block_reason,
        model_call_error=model_call_error,
        surface_report=_get(loop, "surface_report"),
        verification=verification_report,
        attempts=attempts,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


# ---------------------------------------------------------------------------
# JSON conversion (specs/architecture/json-values.md)


def _to_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {(k if isinstance(k, str) else str(k)): _to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [_to_json(item) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return _to_json(value.value)
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return _to_json(to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "__dict__"):
        return {k: _to_json(v) for k, v in vars(value).items()
                if not k.startswith("_") and not callable(v)}
    return repr(value)


# ---------------------------------------------------------------------------
# CLI


class _UsageError(Exception):
    pass


def _frontmatter_lines(text):
    lines = text.splitlines()
    found = []
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            found.append(line)
    return found


def _parse(argv):
    if not argv or argv[0] != "generate":
        raise _UsageError("expected 'generate' as the first word")
    values = {}
    positional = []
    allow_unisolated_exec = False
    i = 1
    while i < len(argv):
        token = argv[i]
        if token.startswith("--"):
            name, eq, value = token.partition("=")
            if token == "--allow-unisolated-exec":
                allow_unisolated_exec = True
            elif name in _VALUE_FLAGS:
                if not eq:
                    i += 1
                    if i >= len(argv):
                        raise _UsageError(f"{name} needs a value")
                    value = argv[i]
                values[name] = value
            else:
                raise _UsageError(f"unknown argument {token}")
        elif positional:
            raise _UsageError(f"unknown argument {token}")
        else:
            positional.append(token)
        i += 1

    if not positional:
        raise _UsageError("missing <component-id>")
    component_id = positional[0]
    if "--model" not in values:
        raise _UsageError("missing --model")

    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        raise _UsageError("--seed must be an integer") from None

    flag_max_attempts = None
    if "--max-attempts" in values:
        try:
            flag_max_attempts = int(values["--max-attempts"])
        except ValueError:
            raise _UsageError("--max-attempts must be an integer of at least 1") from None
        if flag_max_attempts < 1:
            raise _UsageError("--max-attempts must be an integer of at least 1")

    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"invalid --format {fmt}")

    flag_mode = values.get("--mode")
    if flag_mode is not None and flag_mode not in ("single", "agentic"):
        raise _UsageError(f"invalid --mode {flag_mode}")

    repo_root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()

    toml_path = repo_root / "hotdocs.toml"
    table = {}
    if toml_path.is_file():
        with open(toml_path, "rb") as handle:
            table = tomllib.load(handle).get("generate", {})
    if "max_attempts" in table:
        file_value = table["max_attempts"]
        if isinstance(file_value, bool) or not isinstance(file_value, int) or file_value < 1:
            raise _UsageError(f"invalid [generate] max_attempts in {toml_path}")
    if "mode" in table and table["mode"] not in ("single", "agentic"):
        raise _UsageError(f"invalid [generate] mode in {toml_path}")
    max_attempts = (flag_max_attempts if flag_max_attempts is not None
                    else table.get("max_attempts", 3))
    mode = flag_mode if flag_mode is not None else table.get("mode", "single")

    slug = component_id[len("comp-"):]
    component_dir = repo_root / "specs" / "components" / slug
    component_md = component_dir / "component.md"
    if not (component_id.startswith("comp-") and component_md.is_file()):
        raise _UsageError(f"unknown component {component_id}")

    retry_feedback = (values["--retry-feedback"].split(",")
                      if "--retry-feedback" in values else None)

    reauthor = None
    if "--reauthor" in values:
        reauthor = values["--reauthor"].split(",")
        if any(entry == "" for entry in reauthor):
            raise _UsageError("--reauthor needs criterion ids")
        frontmatter = _frontmatter_lines(component_md.read_text(encoding="utf-8"))
        if any(re.fullmatch(r"sealed:\s*true", line.strip()) for line in frontmatter):
            raise _UsageError(f"--reauthor does not apply to sealed {component_id}")
        for criterion_id in reauthor:
            criterion_file = component_dir / "acceptance" / f"{criterion_id}.md"
            if not (re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id)
                    and criterion_file.is_file()
                    and any(line.strip() == "Kind: generated-test"
                            for line in criterion_file.read_text(encoding="utf-8").splitlines())):
                raise _UsageError(
                    f"{criterion_id} is not a generated-test criterion of {component_id}")

    return fmt, {
        "component_id": component_id,
        "repo_root": repo_root,
        "model": values["--model"],
        "seed": seed,
        "retry_feedback": retry_feedback,
        "max_attempts": max_attempts,
        "mode": mode,
        "allow_unisolated_exec": allow_unisolated_exec,
        "reauthor": reauthor,
    }


def _text_lines(result):
    lines = [result["component_id"]]
    if result["provenance_hit"]:
        lines.append("provenance hit")
    elif result["reverified"]:
        lines.append("reverified")
    else:
        lines.append(result["block_reason"] or "passed")
    for attempt in result["attempts"]:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    secret_scan = result["secret_scan"]
    verification = result["verification"]
    lines.append(f"license_scan blocked: {_get(license_scan, 'blocked')}")
    lines.append(f"secret_scan flagged: {_get(secret_scan, 'flagged')}")
    error = result["model_call_error"]
    if error:
        lines.append(f"model_call_error: {_get(error, 'category')}: {_get(error, 'message')}")
    if result["block_reason"] == "surface_check_failed":
        for finding in _get(result["surface_report"], "findings") or ():
            lines.append(f"surface: {_get(finding, 'message')}")
    if result["block_reason"] == "test_authoring_failed":
        for criterion in _get(verification, "criteria") or ():
            if _get(criterion, "result") == "fail":
                detail = _get(criterion, "failure_detail")
                lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
    mutation_error = _get(verification, "mutation_error")
    if mutation_error:
        lines.append(f"mutation_error: {mutation_error}")
    if _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    return lines


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        fmt, kwargs = _parse(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2

    result = run_component_gates(**kwargs)

    if fmt == "json":
        print(json.dumps(_to_json(result)))
    else:
        print("\n".join(_text_lines(result)))

    if result["block_reason"] in ("model_call_error", "test_authoring_failed"):
        return 1
    return 0
