"""Component gate runner: one component through its gauntlet (hotdocs generate)."""

import dataclasses
import enum
import importlib.util
import itertools
import json
import math
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePath

_USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--allow-gaps] "
    "[--repo-root=<dir>] [--format=json|text]"
)

_VALUE_FLAGS = (
    "--model", "--seed", "--retry-feedback", "--reauthor", "--max-attempts",
    "--mode", "--repo-root", "--format",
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

_OUTCOME_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}

_LOAD_COUNTER = itertools.count()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _tool_root():
    here = Path(__file__).resolve().parent
    return next((d.parent for d in (here, *here.parents) if d.name == "gen"), here.parent)


def _load_module(slug, repo_root):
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
        self.repo_root = repo_root
        self.modules = {}

    def __call__(self, slug):
        if slug not in self.modules:
            self.modules[slug] = _load_module(slug, self.repo_root)
        return self.modules[slug]


def _result(component_id, **fields):
    base = {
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
    base.update(fields)
    return base


def _verify_and_scan(deps, component_id, repo_root, model, seed, llm_backend):
    test_author, judge = deps("generation-loop").make_closures(model, seed, repo_root, llm_backend)
    report = deps("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author)
    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)
    return report, license_scan, secret_scan


def _snapshot(root, slug):
    tmp = Path(tempfile.mkdtemp(prefix="hotdocs-gate-"))
    existed = {}
    for top in ("gen", "verification"):
        src = root / top / slug
        existed[top] = src.is_dir()
        if existed[top]:
            shutil.copytree(src, tmp / top)
    return tmp, existed


def _keep_failed(root, slug, component_id, tmp, existed):
    failed = root / ".hotdocs" / "failed" / component_id
    shutil.rmtree(failed, ignore_errors=True)
    failed.mkdir(parents=True)
    for top in ("gen", "verification"):
        current = root / top / slug
        if current.is_dir():
            shutil.move(str(current), str(failed / top))
        if existed[top]:
            shutil.copytree(tmp / top, current)


def _block_reason(attempts, verification_report):
    outcome = _get(attempts[-1], "outcome")
    if outcome in _OUTCOME_REASONS:
        return _OUTCOME_REASONS[outcome]
    failed = [c for c in (_get(verification_report, "criteria") or [])
              if _get(c, "result") == "fail"]
    if failed and all(_get(c, "failure_origin") == "test" for c in failed):
        return "test_authoring_failed"
    return "verification_failed"


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------

def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None, retry_feedback=None, *,
    max_attempts=3, mode="single", allow_unisolated_exec=False,
    reauthor=None, allow_gaps=False,
):
    deps = _Deps(repo_root)
    checker = deps("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key)

    key = checker.current_provenance_key(component_id, repo_root)
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)

    short = (bool(_get(check, "hit"))
             and _get(_get(check, "verification_report"), "overall") == "pass"
             and _get(_get(check, "license_scan"), "blocked") is not True)
    if short and not reauthor:
        return _result(
            component_id,
            provenance_hit=True,
            verification=_get(check, "verification_report"),
            license_scan=_get(check, "license_scan"),
            secret_scan=_get(check, "secret_scan"),
        )
    reverify = short or _get(check, "reason") in _REVERIFY_REASONS

    root = Path(repo_root)
    slug = _slug(component_id)
    tmp, existed = _snapshot(root, slug)
    try:
        result = _run_miss(
            deps, component_id, repo_root, model, seed, llm_backend, retry_feedback,
            max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps,
            spec_bundle_hash, gate_versions, spec_bundle_parts, reverify)
        if result["blocked"]:
            _keep_failed(root, slug, component_id, tmp, existed)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return result


def _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key):
    report, license_scan, secret_scan = _verify_and_scan(
        deps, component_id, repo_root, model, seed, llm_backend)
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


def _run_miss(deps, component_id, repo_root, model, seed, llm_backend, retry_feedback,
              max_attempts, mode, allow_unisolated_exec, reauthor, allow_gaps,
              spec_bundle_hash, gate_versions, spec_bundle_parts, reverify):
    root = Path(repo_root)
    slug = _slug(component_id)
    test_dir = root / "verification" / slug / "generated-test"
    for criterion_id in reauthor or []:
        (test_dir / f"test_{criterion_id.lower().replace('-', '_')}.py").unlink(missing_ok=True)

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

    if reverify:
        report, license_scan, secret_scan = _verify_and_scan(
            deps, component_id, repo_root, model, seed, llm_backend)
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            manifest = json.loads(
                (root / "gen" / slug / ".provenance.json").read_text(encoding="utf-8"))
            generation_result = {
                "files": {},
                "spec_bundle_hash": spec_bundle_hash,
                "model": manifest.get("model_pin"),
                "prompt_version": manifest.get("prompt_version"),
                "retry_feedback": manifest.get("retry_feedback"),
            }
            for name, value in manifest.get("generation", {}).items():
                if name != "generator_version":
                    generation_result[name] = value
            inputs = {
                "component_id": component_id,
                "generation_result": generation_result,
                "verification_report": report,
                "license_scan_result": license_scan,
                "secret_scan_result": secret_scan,
                "provenance_hit": False,
                "attempts": manifest.get("attempts"),
                "attempt_history": manifest.get("attempt_history"),
                "gate_versions": gate_versions,
                "spec_bundle_parts": spec_bundle_parts,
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

    bundle = deps("spec-bundle-assembler").assemble(component_id, repo_root=repo_root, mode="cold")

    def on_attempt(attempt, generation_result, verification_report):
        try:
            deps("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report,
                spec_bundle_hash, repo_root)
        except Exception:
            pass

    loop = deps("generation-loop").run_attempts(
        component_id, bundle, repo_root, model, mode=mode, max_attempts=max_attempts,
        retry_feedback=retry_feedback, seed=seed, llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt)
    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    verification_report = _get(loop, "verification_report")
    surface_report = _get(loop, "surface_report")

    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)

    if _get(generation_result, "files") and verification_report is not None:
        inputs = {
            "component_id": component_id,
            "generation_result": generation_result,
            "verification_report": verification_report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": len(attempts),
            "attempt_history": attempts,
            "gate_versions": gate_versions,
            "spec_bundle_parts": spec_bundle_parts,
        }
        deps("provenance-writer").write_provenance(component_id, inputs, repo_root)

    block_reason = None
    if not _get(loop, "passed"):
        block_reason = _block_reason(attempts, verification_report)
    return _result(
        component_id,
        blocked=block_reason is not None,
        block_reason=block_reason,
        model_call_error=(_get(generation_result, "model_call_error")
                          if block_reason == "model_call_error" else None),
        surface_report=surface_report,
        verification=verification_report,
        attempts=attempts,
        contradictions=contradictions,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


# ---------------------------------------------------------------------------
# JSON conversion (specs/architecture/json-values.md)
# ---------------------------------------------------------------------------

def _to_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {(k if isinstance(k, str) else str(k)): _to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [_to_json(v) for v in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return _to_json(value.value)
    if callable(getattr(value, "to_dict", None)):
        return _to_json(value.to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "__dict__"):
        return {k: _to_json(v) for k, v in vars(value).items()
                if not k.startswith("_") and not callable(v)}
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
        if token.startswith("--"):
            name, eq, value = token.partition("=")
            if name in _BOOL_FLAGS and not eq:
                opts[name] = True
            elif name in _VALUE_FLAGS:
                if not eq:
                    i += 1
                    if i >= len(argv):
                        raise _UsageError(f"{name} needs a value")
                    value = argv[i]
                opts[name] = value
            else:
                raise _UsageError(f"unknown argument {token}")
        else:
            positionals.append(token)
        i += 1
    if not positionals:
        raise _UsageError("missing <component-id>")
    if len(positionals) > 1:
        raise _UsageError(f"unknown argument {positionals[1]}")
    return positionals[0], opts


def _is_sealed(component_md):
    lines = component_md.read_text(encoding="utf-8").splitlines()
    front = []
    if lines and lines[0].strip() == "---":
        front = list(itertools.takewhile(lambda line: line.strip() != "---", lines[1:]))
    return any(line.partition(":")[0].strip() == "sealed"
               and line.partition(":")[2].strip().lower() == "true" for line in front)


def _is_generated_test(criterion_id, acceptance_dir):
    if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id):
        return False
    path = acceptance_dir / f"{criterion_id}.md"
    if not path.is_file():
        return False
    return any(line.strip() == "Kind: generated-test"
               for line in path.read_text(encoding="utf-8").splitlines())


def _validate(component_id, opts):
    if "--model" not in opts:
        raise _UsageError("missing --model")
    root = Path(opts["--repo-root"]) if "--repo-root" in opts else Path.cwd()
    slug = _slug(component_id)
    component_md = root / "specs" / "components" / slug / "component.md"
    if not component_id.startswith("comp-") or not component_md.is_file():
        raise _UsageError(f"unknown component {component_id}")

    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        raise _UsageError("--seed must be an integer") from None

    max_attempts = None
    if "--max-attempts" in opts:
        try:
            max_attempts = int(opts["--max-attempts"])
        except ValueError:
            raise _UsageError("--max-attempts must be an integer of at least 1") from None
        if max_attempts < 1:
            raise _UsageError("--max-attempts must be an integer of at least 1")

    output_format = opts.get("--format", "text")
    if output_format not in _FORMATS:
        raise _UsageError(f"invalid --format {output_format}")

    mode = opts.get("--mode")
    if mode is not None and mode not in _MODES:
        raise _UsageError(f"invalid --mode {mode}")

    table = {}
    toml_path = root / "hotdocs.toml"
    if toml_path.is_file():
        with open(toml_path, "rb") as handle:
            table = tomllib.load(handle).get("generate", {})
    if "max_attempts" in table:
        value = table["max_attempts"]
        if type(value) is not int or value < 1:
            raise _UsageError(
                f"{toml_path}: [generate] max_attempts must be an integer of at least 1")
        if max_attempts is None:
            max_attempts = value
    if "mode" in table:
        value = table["mode"]
        if value not in _MODES:
            raise _UsageError(f"{toml_path}: [generate] mode must be single or agentic")
        if mode is None:
            mode = value

    retry_feedback = None
    if "--retry-feedback" in opts:
        retry_feedback = opts["--retry-feedback"].split(",")

    reauthor = None
    if "--reauthor" in opts:
        reauthor = opts["--reauthor"].split(",")
        if any(not criterion_id for criterion_id in reauthor):
            raise _UsageError("--reauthor needs criterion ids")
        if _is_sealed(component_md):
            raise _UsageError(f"--reauthor does not apply to sealed {component_id}")
        acceptance_dir = root / "specs" / "components" / slug / "acceptance"
        for criterion_id in reauthor:
            if not _is_generated_test(criterion_id, acceptance_dir):
                raise _UsageError(
                    f"{criterion_id} is not a generated-test criterion of {component_id}")

    return {
        "repo_root": root,
        "model": opts["--model"],
        "seed": seed,
        "retry_feedback": retry_feedback,
        "max_attempts": 3 if max_attempts is None else max_attempts,
        "mode": "single" if mode is None else mode,
        "allow_unisolated_exec": "--allow-unisolated-exec" in opts,
        "reauthor": reauthor,
        "allow_gaps": "--allow-gaps" in opts,
        "format": output_format,
    }


def _text_lines(component_id, result):
    if result["provenance_hit"]:
        status = "provenance hit"
    elif result["reverified"]:
        status = "reverified"
    elif result["blocked"]:
        status = result["block_reason"]
    else:
        status = "passed"
    lines = [f"{component_id}: {status}"]
    for attempt in result["attempts"] or []:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    secret_scan = result["secret_scan"]
    lines.append(f"license_scan blocked: {json.dumps(_to_json(_get(license_scan, 'blocked')))}")
    lines.append(f"secret_scan flagged: {json.dumps(_to_json(_get(secret_scan, 'flagged')))}")

    error = result["model_call_error"]
    if error:
        lines.append(f"model_call_error: {_get(error, 'category')}: {_get(error, 'message')}")

    block_reason = result["block_reason"]
    report = result["verification"]
    if block_reason == "surface_check_failed":
        for finding in _get(result["surface_report"], "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    if block_reason in ("test_authoring_failed", "verification_failed"):
        for criterion in _get(report, "criteria") or []:
            if _get(criterion, "result") != "fail":
                continue
            detail = _get(criterion, "failure_detail")
            lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
            for name in ("expected", "actual"):
                if detail is not None and _has(detail, name):
                    lines.append(f"  {name}: {repr(_get(detail, name))[:300]}")
    if block_reason == "spec_contradiction":
        for gap in result["contradictions"] or []:
            lines.append(f"{_get(gap, 'criterion_id')}: contradiction: {_get(gap, 'missing')}")

    mutation_error = _get(report, "mutation_error")
    if mutation_error:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if score is not None and threshold is not None and score < threshold:
        lines.append(
            f"mutation: {score:.3f} ({_get(report, 'mutation_killed')}/"
            f"{_get(report, 'mutation_mutants')}) < {threshold:.2f}")
        for survivor in _get(report, "mutation_survivors") or []:
            lines.append(f"  survived: {survivor}")

    if _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    return lines


def _is_precondition_failure(exc):
    return any(cls.__name__ == "PreconditionFailure" for cls in type(exc).__mro__)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    try:
        component_id, opts = _parse(argv)
        args = _validate(component_id, opts)
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(_USAGE, file=sys.stderr)
        return 2

    try:
        result = run_component_gates(
            component_id, args["repo_root"], args["model"], args["seed"], None,
            args["retry_feedback"],
            max_attempts=args["max_attempts"], mode=args["mode"],
            allow_unisolated_exec=args["allow_unisolated_exec"],
            reauthor=args["reauthor"], allow_gaps=args["allow_gaps"],
        )
    except Exception as exc:
        if not _is_precondition_failure(exc):
            raise
        print(f"generate: {component_id}: {exc}", file=sys.stderr)
        return 1

    if args["format"] == "json":
        print(json.dumps(_to_json(result)))
    else:
        print("\n".join(_text_lines(component_id, result)))
    return 1 if result["blocked"] else 0
