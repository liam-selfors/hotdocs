"""Component Gate Runner: runs one component through its gauntlet.

`run_component_gates` checks provenance, re-verifies or generates on a miss,
scans, records attempts and writes provenance, giving one
`ComponentPipelineResult` dict. `main` is the `hotdocs generate` CLI.
"""

import dataclasses
import enum
import importlib.util
import itertools
import json
import math
import pathlib
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from pathlib import Path

USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--allow-gaps] "
    "[--repo-root=<dir>] [--format=json|text]"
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
_BOOL_FLAGS = ("--allow-unisolated-exec", "--allow-gaps")
_MODES = ("single", "agentic")
_FORMATS = ("json", "text")

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "spec_bundle_hash differs",
)

_LOAD_COUNTER = itertools.count()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get(obj, name):
    """Read `name` from a dict or an object (dual access)."""
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


class _Deps:
    """Loads each dependency afresh for one run, on its first call."""

    def __init__(self, repo_root):
        self.repo_root = repo_root
        self.modules = {}

    def __call__(self, slug):
        if slug not in self.modules:
            module_name = slug.replace("-", "_")
            directory = Path(self.repo_root) / "gen" / slug
            if not directory.is_dir():
                directory = _tool_root() / "gen" / slug
            path = directory / f"{module_name}.py"
            load_name = f"_component_gate_runner_{module_name}_{next(_LOAD_COUNTER)}"
            spec = importlib.util.spec_from_file_location(load_name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[load_name] = module
            spec.loader.exec_module(module)
            self.modules[slug] = module
        return self.modules[slug]


def _result(component_id, **fields):
    result = {
        "component_id": component_id,
        "provenance_hit": False,
        "reverified": False,
        "blocked": False,
        "block_reason": None,
        "model_call_error": None,
        "surface_report": None,
        "verification": None,
        "attempts": [],
        "contradictions": [],
        "license_scan": None,
        "secret_scan": None,
    }
    result.update(fields)
    return result


def _scans(deps, component_id, repo_root):
    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)
    return license_scan, secret_scan


def _block_reason(last_attempt, report):
    outcome = _get(last_attempt, "outcome")
    if outcome == "generation_failed":
        return "model_call_error"
    if outcome == "surface_failed":
        return "surface_check_failed"
    if outcome == "refused":
        return "refused"
    failed = [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]
    if failed and all(_get(c, "failure_origin") == "test" for c in failed):
        return "test_authoring_failed"
    return "verification_failed"


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------


def run_component_gates(
    component_id,
    repo_root,
    model,
    seed=0,
    llm_backend=None,
    retry_feedback=None,
    *,
    max_attempts=3,
    mode="single",
    allow_unisolated_exec=False,
    reauthor=None,
    allow_gaps=False,
):
    deps = _Deps(repo_root)
    checker = deps("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key)

    key = checker.current_provenance_key(component_id, repo_root)
    check = checker.check_provenance(
        component_id,
        _get(key, "spec_bundle_hash"),
        _get(key, "gate_versions"),
        repo_root,
        _get(key, "spec_bundle_parts"),
    )
    if (
        _get(check, "hit")
        and _get(_get(check, "verification_report"), "overall") == "pass"
        and _get(_get(check, "license_scan"), "blocked") is not True
    ):
        return _result(
            component_id,
            provenance_hit=True,
            verification=_get(check, "verification_report"),
            license_scan=_get(check, "license_scan"),
            secret_scan=_get(check, "secret_scan"),
        )

    root = Path(repo_root)
    slug = _slug(component_id)
    dirs = {"gen": root / "gen" / slug, "verification": root / "verification" / slug}
    tmp = Path(tempfile.mkdtemp())
    try:
        for name, directory in dirs.items():
            if directory.is_dir():
                shutil.copytree(directory, tmp / name, symlinks=True)
        result = _run_miss(
            deps, component_id, repo_root, key, check, model, seed, llm_backend,
            retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps,
        )
        if result["blocked"]:
            _keep_failed(root, component_id, dirs, tmp)
        return result
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _keep_failed(root, component_id, dirs, tmp):
    failed = root / ".hotdocs" / "failed" / component_id
    if failed.exists():
        shutil.rmtree(failed)
    failed.mkdir(parents=True)
    for name, directory in dirs.items():
        if directory.exists():
            shutil.move(str(directory), str(failed / name))
        if (tmp / name).exists():
            shutil.move(str(tmp / name), str(directory))


def _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key):
    test_author, judge = deps("generation-loop").make_closures(model, seed, repo_root, llm_backend)
    report = deps("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )
    license_scan, secret_scan = _scans(deps, component_id, repo_root)
    inputs = {
        "component_id": component_id,
        "owners": _get(sealed_key, "owners"),
        "source_path": _get(sealed_key, "source_path"),
        "source_hash": _get(sealed_key, "source_hash"),
        "verifier_version": _get(sealed_key, "verifier_version"),
        "verification_report": report,
    }
    deps("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)
    blocked = _get(report, "overall") == "fail"
    return _result(
        component_id,
        blocked=blocked,
        block_reason="verification_failed" if blocked else None,
        verification=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


def _run_miss(
    deps, component_id, repo_root, key, check, model, seed, llm_backend,
    retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps,
):
    root = Path(repo_root)
    slug = _slug(component_id)
    for criterion_id in reauthor or []:
        test_file = (
            root / "verification" / slug / "generated-test"
            / f"test_{criterion_id.lower().replace('-', '_')}.py"
        )
        if test_file.exists():
            test_file.unlink()

    try:
        contradictions = deps("spec-reviewer").open_contradictions(component_id, repo_root)
    except Exception:
        contradictions = []
    if contradictions and not allow_gaps:
        return _result(
            component_id,
            blocked=True,
            block_reason="spec_contradiction",
            contradictions=contradictions,
        )

    if _get(check, "reason") in _REVERIFY_REASONS:
        reverified = _reverify(
            deps, component_id, repo_root, key, model, seed, llm_backend, contradictions
        )
        if reverified is not None:
            return reverified

    bundle = deps("spec-bundle-assembler").assemble(component_id, repo_root=repo_root, mode="cold")

    def on_attempt(attempt, generation_result, verification_report):
        try:
            deps("provenance-tracker").write_attempt_record(
                component_id,
                generation_result,
                verification_report,
                _get(key, "spec_bundle_hash"),
                repo_root,
            )
        except Exception:
            pass

    loop = deps("generation-loop").run_attempts(
        component_id,
        bundle,
        repo_root,
        model,
        mode=mode,
        max_attempts=max_attempts,
        retry_feedback=retry_feedback,
        seed=seed,
        llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec,
        on_attempt=on_attempt,
    )
    license_scan, secret_scan = _scans(deps, component_id, repo_root)

    generation_result = _get(loop, "generation_result")
    report = _get(loop, "verification_report")
    attempts = _get(loop, "attempts")
    if _get(generation_result, "files") and report is not None:
        inputs = {
            "component_id": component_id,
            "generation_result": generation_result,
            "verification_report": report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": len(attempts),
            "attempt_history": attempts,
            "gate_versions": _get(key, "gate_versions"),
            "spec_bundle_parts": _get(key, "spec_bundle_parts"),
        }
        deps("provenance-writer").write_provenance(component_id, inputs, repo_root)

    common = {
        "surface_report": _get(loop, "surface_report"),
        "verification": report,
        "attempts": attempts,
        "contradictions": contradictions,
        "license_scan": license_scan,
        "secret_scan": secret_scan,
    }
    if _get(loop, "passed"):
        return _result(component_id, **common)
    reason = _block_reason(attempts[-1], report)
    return _result(
        component_id,
        blocked=True,
        block_reason=reason,
        model_call_error=(
            _get(generation_result, "model_call_error") if reason == "model_call_error" else None
        ),
        **common,
    )


def _reverify(deps, component_id, repo_root, key, model, seed, llm_backend, contradictions):
    test_author, judge = deps("generation-loop").make_closures(model, seed, repo_root, llm_backend)
    report = deps("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )
    license_scan, secret_scan = _scans(deps, component_id, repo_root)
    if _get(report, "overall") != "pass" or _get(license_scan, "blocked") is True:
        return None

    manifest_path = Path(repo_root) / "gen" / _slug(component_id) / ".provenance.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    generation_result = {
        "files": {},
        "spec_bundle_hash": _get(key, "spec_bundle_hash"),
        "model": manifest["model_pin"],
        "prompt_version": manifest["prompt_version"],
        "retry_feedback": manifest["retry_feedback"],
    }
    generation_result.update(
        {k: v for k, v in manifest["generation"].items() if k != "generator_version"}
    )
    inputs = {
        "component_id": component_id,
        "generation_result": generation_result,
        "verification_report": report,
        "license_scan_result": license_scan,
        "secret_scan_result": secret_scan,
        "provenance_hit": False,
        "attempts": manifest["attempts"],
        "attempt_history": manifest["attempt_history"],
        "gate_versions": _get(key, "gate_versions"),
        "spec_bundle_parts": _get(key, "spec_bundle_parts"),
    }
    deps("provenance-writer").write_provenance(component_id, inputs, repo_root)
    return _result(
        component_id,
        reverified=True,
        verification=report,
        contradictions=contradictions,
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
        return [to_json(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted(
            (to_json(item) for item in value),
            key=lambda item: json.dumps(item, sort_keys=True),
        )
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


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class _UsageError(Exception):
    pass


def _parse(argv):
    if not argv or argv[0] != "generate":
        raise _UsageError("expected first word generate")
    opts = {}
    positionals = []
    i = 1
    while i < len(argv):
        token = argv[i]
        name = token.split("=", 1)[0]
        if token in _BOOL_FLAGS:
            opts[token] = True
        elif "=" in token and name in _VALUE_FLAGS:
            opts[name] = token.split("=", 1)[1]
        elif token in _VALUE_FLAGS:
            if i + 1 >= len(argv):
                raise _UsageError(f"{token} needs a value")
            opts[token] = argv[i + 1]
            i += 1
        elif token.startswith("-") or positionals:
            raise _UsageError(f"unknown argument {token}")
        else:
            positionals.append(token)
        i += 1
    return opts, positionals


def _is_sealed(component_md):
    lines = component_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            return False
        key, _, value = line.partition(":")
        if key.strip() == "sealed" and value.strip() == "true":
            return True
    return False


def _is_generated_test_criterion(repo_root, slug, criterion_id):
    if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id):
        return False
    path = repo_root / "specs" / "components" / slug / "acceptance" / f"{criterion_id}.md"
    return path.is_file() and any(
        line.strip() == "Kind: generated-test"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def _validated(argv):
    opts, positionals = _parse(argv)
    if not positionals:
        raise _UsageError("missing <component-id>")
    component_id = positionals[0]
    model = opts.get("--model")
    if model is None:
        raise _UsageError("missing --model")
    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        raise _UsageError("--seed must be an integer")
    max_attempts = None
    if "--max-attempts" in opts:
        try:
            max_attempts = int(opts["--max-attempts"])
        except ValueError:
            raise _UsageError("--max-attempts must be an integer of at least 1")
        if max_attempts < 1:
            raise _UsageError("--max-attempts must be an integer of at least 1")
    mode = opts.get("--mode")
    if mode is not None and mode not in _MODES:
        raise _UsageError(f"invalid --mode {mode}")
    fmt = opts.get("--format", "text")
    if fmt not in _FORMATS:
        raise _UsageError(f"invalid --format {fmt}")
    repo_root = Path(opts["--repo-root"]) if "--repo-root" in opts else Path.cwd()

    toml_path = repo_root / "hotdocs.toml"
    if toml_path.is_file():
        with open(toml_path, "rb") as handle:
            table = tomllib.load(handle).get("generate", {})
        if "max_attempts" in table:
            value = table["max_attempts"]
            if not (isinstance(value, int) and not isinstance(value, bool) and value >= 1):
                raise _UsageError(
                    f"{toml_path}: [generate] max_attempts must be an integer of at least 1"
                )
            if max_attempts is None:
                max_attempts = value
        if "mode" in table:
            value = table["mode"]
            if value not in _MODES:
                raise _UsageError(f"{toml_path}: [generate] mode must be single or agentic")
            if mode is None:
                mode = value

    slug = _slug(component_id)
    component_md = repo_root / "specs" / "components" / slug / "component.md"
    if not (component_id.startswith("comp-") and component_md.is_file()):
        raise _UsageError(f"unknown component {component_id}")

    reauthor = None
    if "--reauthor" in opts:
        reauthor = opts["--reauthor"].split(",")
        if "" in reauthor:
            raise _UsageError("--reauthor needs criterion ids")
        if _is_sealed(component_md):
            raise _UsageError(f"--reauthor does not apply to sealed {component_id}")
        for criterion_id in reauthor:
            if not _is_generated_test_criterion(repo_root, slug, criterion_id):
                raise _UsageError(
                    f"{criterion_id} is not a generated-test criterion of {component_id}"
                )

    retry_feedback = (
        opts["--retry-feedback"].split(",") if "--retry-feedback" in opts else None
    )
    return {
        "component_id": component_id,
        "repo_root": repo_root,
        "model": model,
        "seed": seed,
        "retry_feedback": retry_feedback,
        "max_attempts": 3 if max_attempts is None else max_attempts,
        "mode": "single" if mode is None else mode,
        "allow_unisolated_exec": "--allow-unisolated-exec" in opts,
        "reauthor": reauthor,
        "allow_gaps": "--allow-gaps" in opts,
        "format": fmt,
    }


def _text(result):
    if result["provenance_hit"]:
        status = "provenance hit"
    elif result["reverified"]:
        status = "reverified"
    elif result["blocked"]:
        status = result["block_reason"]
    else:
        status = "passed"
    lines = [f"{result['component_id']}: {status}"]
    for attempt in result["attempts"]:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    lines.append(f"license_scan blocked: {json.dumps(to_json(_get(license_scan, 'blocked')))}")
    lines.append(
        f"secret_scan flagged: {json.dumps(to_json(_get(result['secret_scan'], 'flagged')))}"
    )
    error = result["model_call_error"]
    if error is not None:
        lines.append(f"model_call_error: {_get(error, 'category')}: {_get(error, 'message')}")
    reason = result["block_reason"]
    if reason == "surface_check_failed":
        for finding in _get(result["surface_report"], "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    report = result["verification"]
    if reason in ("test_authoring_failed", "verification_failed"):
        for criterion in _get(report, "criteria") or []:
            if _get(criterion, "result") == "fail":
                detail = _get(criterion, "failure_detail")
                lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
                for name in ("expected", "actual"):
                    if _has(detail, name):
                        lines.append(f"  {name}: {repr(_get(detail, name))[:300]}")
    if reason == "spec_contradiction":
        for gap in result["contradictions"]:
            lines.append(f"{_get(gap, 'criterion_id')}: contradiction: {_get(gap, 'missing')}")
    mutation_error = _get(report, "mutation_error")
    if mutation_error is not None:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if score is not None and score < threshold:
        lines.append(
            f"mutation: {score:.3f} ({_get(report, 'mutation_killed')}/"
            f"{_get(report, 'mutation_mutants')}) < {threshold:.2f}"
        )
        for survivor in _get(report, "mutation_survivors") or []:
            lines.append(f"  survived: {survivor}")
    if _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    return "\n".join(lines)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        args = _validated(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    try:
        result = run_component_gates(
            args["component_id"],
            args["repo_root"],
            args["model"],
            seed=args["seed"],
            retry_feedback=args["retry_feedback"],
            max_attempts=args["max_attempts"],
            mode=args["mode"],
            allow_unisolated_exec=args["allow_unisolated_exec"],
            reauthor=args["reauthor"],
            allow_gaps=args["allow_gaps"],
        )
    except Exception as exc:
        if not any(cls.__name__ == "PreconditionFailure" for cls in type(exc).__mro__):
            raise
        print(f"generate: {args['component_id']}: {exc}", file=sys.stderr)
        return 1
    if args["format"] == "json":
        print(json.dumps(to_json(result)))
    else:
        print(_text(result))
    return 1 if result["blocked"] else 0
