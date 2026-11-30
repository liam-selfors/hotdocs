"""Component Gate Runner: runs one component through its gauntlet.

`run_component_gates` is the library entry point and `main` implements
`hotdocs generate` (specs/architecture/generate-cli.md).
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

_LOAD_COUNTER = itertools.count()

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
)

_OUTCOME_BLOCK_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}

USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--repo-root=<dir>] "
    "[--format=json|text]"
)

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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return Path(__file__).resolve().parent


def _load(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module}.py"
    name = f"_component_gate_runner_dep_{module}_{next(_LOAD_COUNTER)}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class _Deps:
    """Loads each dependency afresh per run, only on its first call."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._modules = {}

    def get(self, slug):
        if slug not in self._modules:
            self._modules[slug] = _load(slug, self._repo_root)
        return self._modules[slug]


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
        "attempts": [] if attempts is None else attempts,
        "license_scan": license_scan,
        "secret_scan": secret_scan,
    }


def _verification_block_reason(report):
    failed = [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]
    if failed and all(_get(c, "failure_origin") == "test" for c in failed):
        return "test_authoring_failed"
    return "verification_failed"


def _scans(deps, component_id, repo_root):
    license_scan = deps.get("license-scanner").scan(component_id, repo_root)
    secret_scan = deps.get("secret-scanner").scan(repo_root)
    return license_scan, secret_scan


def _verify_committed(deps, component_id, repo_root, model, seed, llm_backend):
    test_author, judge = deps.get("generation-loop").make_closures(
        model, seed, repo_root, llm_backend
    )
    return deps.get("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )


def _count_attempt_files(component_id, repo_root):
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    if not directory.is_dir():
        return 0
    return sum(1 for p in directory.iterdir() if p.is_file())


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------


def _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key):
    report = _verify_committed(deps, component_id, repo_root, model, seed, llm_backend)
    license_scan, secret_scan = _scans(deps, component_id, repo_root)
    inputs = {
        "component_id": component_id,
        "owners": _get(sealed_key, "owners"),
        "source_path": _get(sealed_key, "source_path"),
        "source_hash": _get(sealed_key, "source_hash"),
        "verifier_version": _get(sealed_key, "verifier_version"),
        "verification_report": report,
    }
    deps.get("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)
    blocked = _get(report, "overall") == "fail"
    return _result(
        component_id,
        blocked=blocked,
        block_reason="verification_failed" if blocked else None,
        verification=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None,
    retry_feedback=None, *, max_attempts=3, mode="single",
    allow_unisolated_exec=False, reauthor=None,
):
    deps = _Deps(repo_root)
    checker = deps.get("provenance-checker")

    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key)

    key = checker.current_provenance_key(component_id, repo_root)
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts
    )
    hit_report = _get(check, "verification_report")
    hit_license = _get(check, "license_scan")
    if (
        _get(check, "hit")
        and _get(hit_report, "overall") == "pass"
        and _get(hit_license, "blocked") is not True
    ):
        return _result(
            component_id,
            provenance_hit=True,
            verification=hit_report,
            license_scan=hit_license,
            secret_scan=_get(check, "secret_scan"),
        )

    slug = _slug(component_id)
    for criterion_id in reauthor or []:
        test_file = (
            Path(repo_root) / "verification" / slug / "generated-test"
            / f"test_{criterion_id.lower().replace('-', '_')}.py"
        )
        if test_file.exists():
            test_file.unlink()

    writer_inputs_common = {
        "gate_versions": gate_versions,
        "spec_bundle_parts": spec_bundle_parts,
    }

    if _get(check, "reason") in _REVERIFY_REASONS:
        report = _verify_committed(deps, component_id, repo_root, model, seed, llm_backend)
        license_scan, secret_scan = _scans(deps, component_id, repo_root)
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            manifest_path = Path(repo_root) / "gen" / slug / ".provenance.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            generation_result = {
                "files": {},
                "spec_bundle_hash": spec_bundle_hash,
                "model": manifest.get("model_pin"),
                "prompt_version": manifest.get("prompt_version"),
                "retry_feedback": manifest.get("retry_feedback"),
            }
            for field, value in manifest.get("generation", {}).items():
                if field != "generator_version":
                    generation_result[field] = value
            inputs = {
                "component_id": component_id,
                "generation_result": generation_result,
                "verification_report": report,
                "license_scan_result": license_scan,
                "secret_scan_result": secret_scan,
                "provenance_hit": False,
                "attempts": manifest.get("attempts"),
                "attempt_history": manifest.get("attempt_history"),
                **writer_inputs_common,
            }
            deps.get("provenance-writer").write_provenance(component_id, inputs, repo_root)
            return _result(
                component_id,
                reverified=True,
                verification=report,
                license_scan=license_scan,
                secret_scan=secret_scan,
            )

    bundle = deps.get("spec-bundle-assembler").assemble(
        component_id, repo_root=repo_root, mode="cold"
    )

    def on_attempt(attempt, generation_result, verification_report):
        try:
            deps.get("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report,
                spec_bundle_hash, repo_root,
            )
        except Exception:
            pass

    loop = deps.get("generation-loop").run_attempts(
        component_id, bundle, repo_root, model,
        mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback,
        seed=seed, llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt,
    )
    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    verification_report = _get(loop, "verification_report")
    surface_report = _get(loop, "surface_report")

    license_scan, secret_scan = _scans(deps, component_id, repo_root)

    if _get(generation_result, "files") and verification_report is not None:
        inputs = {
            "component_id": component_id,
            "generation_result": generation_result,
            "verification_report": verification_report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": _count_attempt_files(component_id, repo_root),
            "attempt_history": attempts,
            **writer_inputs_common,
        }
        deps.get("provenance-writer").write_provenance(component_id, inputs, repo_root)

    blocked = False
    block_reason = None
    model_call_error = None
    if not _get(loop, "passed"):
        blocked = True
        outcome = _get(attempts[-1], "outcome")
        if outcome == "verification_failed":
            block_reason = _verification_block_reason(verification_report)
        else:
            block_reason = _OUTCOME_BLOCK_REASONS[outcome]
        if block_reason == "model_call_error":
            model_call_error = _get(generation_result, "model_call_error")

    return _result(
        component_id,
        blocked=blocked,
        block_reason=block_reason,
        model_call_error=model_call_error,
        surface_report=surface_report,
        verification=verification_report,
        attempts=attempts,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


# ---------------------------------------------------------------------------
# JSON conversion (specs/architecture/json-values.md)
# ---------------------------------------------------------------------------


def to_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {(k if isinstance(k, str) else str(k)): to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(v) for v in value]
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
        return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "__dict__"):
        return {
            k: to_json(v) for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class _UsageError(Exception):
    pass


def _is_sealed(component_md):
    text = component_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, _, val = line.partition(":")
        if key.strip() == "sealed" and val.strip() == "true":
            return True
    return False


def _is_generated_test_criterion(repo_root, slug, criterion_id):
    if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id):
        return False
    path = repo_root / "specs" / "components" / slug / "acceptance" / f"{criterion_id}.md"
    if not path.is_file():
        return False
    return any(
        line.strip() == "Kind: generated-test"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def _parse(argv):
    if not argv or argv[0] != "generate":
        raise _UsageError("expected 'generate' as the first word")
    opts = {}
    allow = False
    component_id = None
    tokens = argv[1:]
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("--"):
            name, eq, value = tok.partition("=")
            if name in _VALUE_FLAGS:
                if not eq:
                    if i + 1 >= len(tokens):
                        raise _UsageError(f"{name} needs a value")
                    i += 1
                    value = tokens[i]
                opts[name] = value
            elif tok == "--allow-unisolated-exec":
                allow = True
            else:
                raise _UsageError(f"unknown argument {tok}")
        elif component_id is None:
            component_id = tok
        else:
            raise _UsageError(f"unknown argument {tok}")
        i += 1

    if component_id is None:
        raise _UsageError("missing <component-id>")
    if "--model" not in opts:
        raise _UsageError("missing --model")
    fmt = opts.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"invalid --format {fmt}")
    mode = opts.get("--mode")
    if mode is not None and mode not in ("single", "agentic"):
        raise _UsageError(f"invalid --mode {mode}")
    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        raise _UsageError(f"--seed must be an integer: {opts['--seed']}") from None
    max_attempts = None
    if "--max-attempts" in opts:
        try:
            max_attempts = int(opts["--max-attempts"])
        except ValueError:
            max_attempts = 0
        if max_attempts < 1:
            raise _UsageError(
                f"--max-attempts must be an integer of at least 1: {opts['--max-attempts']}"
            )

    repo_root = Path(opts["--repo-root"]) if "--repo-root" in opts else Path.cwd()
    slug = _slug(component_id)
    component_md = repo_root / "specs" / "components" / slug / "component.md"
    if not component_id.startswith("comp-") or not component_md.is_file():
        raise _UsageError(f"unknown component {component_id}")

    toml_path = repo_root / "hotdocs.toml"
    table = {}
    if toml_path.is_file():
        with toml_path.open("rb") as fh:
            table = tomllib.load(fh).get("generate", {})
    if "max_attempts" in table:
        file_max = table["max_attempts"]
        if not isinstance(file_max, int) or isinstance(file_max, bool) or file_max < 1:
            raise _UsageError(f"invalid [generate] max_attempts in {toml_path}")
        if max_attempts is None:
            max_attempts = file_max
    if "mode" in table:
        file_mode = table["mode"]
        if file_mode not in ("single", "agentic"):
            raise _UsageError(f"invalid [generate] mode in {toml_path}")
        if mode is None:
            mode = file_mode

    retry_feedback = None
    if "--retry-feedback" in opts:
        retry_feedback = opts["--retry-feedback"].split(",")

    reauthor = None
    if "--reauthor" in opts:
        reauthor = opts["--reauthor"].split(",")
        if any(entry == "" for entry in reauthor):
            raise _UsageError("--reauthor needs criterion ids")
        if _is_sealed(component_md):
            raise _UsageError(f"--reauthor does not apply to sealed {component_id}")
        for criterion_id in reauthor:
            if not _is_generated_test_criterion(repo_root, slug, criterion_id):
                raise _UsageError(
                    f"{criterion_id} is not a generated-test criterion of {component_id}"
                )

    return {
        "component_id": component_id,
        "repo_root": repo_root,
        "model": opts["--model"],
        "seed": seed,
        "retry_feedback": retry_feedback,
        "max_attempts": 3 if max_attempts is None else max_attempts,
        "mode": "single" if mode is None else mode,
        "allow_unisolated_exec": allow,
        "reauthor": reauthor,
        "format": fmt,
    }


def _print_text(result):
    if result["provenance_hit"]:
        status = "provenance hit"
    elif result["reverified"]:
        status = "reverified"
    else:
        status = result["block_reason"] or "passed"
    print(f"{result['component_id']}: {status}")
    for attempt in result["attempts"]:
        print(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    print(f"license_scan blocked: {_get(license_scan, 'blocked')}")
    print(f"secret_scan flagged: {_get(result['secret_scan'], 'flagged')}")
    mce = result["model_call_error"]
    if mce:
        print(f"model_call_error: {_get(mce, 'category')}: {_get(mce, 'message')}")
    if result["block_reason"] == "surface_check_failed":
        for finding in _get(result["surface_report"], "findings") or []:
            print(f"surface: {_get(finding, 'message')}")
    verification = result["verification"]
    if result["block_reason"] == "test_authoring_failed":
        for criterion in _get(verification, "criteria") or []:
            if _get(criterion, "result") == "fail":
                detail = _get(criterion, "failure_detail")
                print(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
    mutation_error = _get(verification, "mutation_error")
    if mutation_error:
        message = mutation_error if isinstance(mutation_error, str) else _get(mutation_error, "message")
        print(f"mutation_error: {message}")
    if _get(license_scan, "evaluated") is False:
        print(f"license_scan not evaluated: {_get(license_scan, 'reason')}")


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        args = _parse(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2

    result = run_component_gates(
        args["component_id"], args["repo_root"], args["model"], args["seed"],
        None, args["retry_feedback"],
        max_attempts=args["max_attempts"], mode=args["mode"],
        allow_unisolated_exec=args["allow_unisolated_exec"],
        reauthor=args["reauthor"],
    )

    if args["format"] == "json":
        print(json.dumps(to_json(result)))
    else:
        _print_text(result)

    if result["block_reason"] in ("model_call_error", "test_authoring_failed"):
        return 1
    return 0
