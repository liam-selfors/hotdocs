"""Component gate runner: one component through its gauntlet (`hotdocs generate`)."""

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

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "spec_bundle_hash differs",
    "tests differ",
    "records differ",
)

_LOAD_COUNTER = itertools.count()

_USAGE = (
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


# ---------------------------------------------------------------------------
# Value helpers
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
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(
            (to_json(v) for v in value), key=lambda x: json.dumps(x, sort_keys=True)
        )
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
            k: to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


# ---------------------------------------------------------------------------
# Dependency loading
# ---------------------------------------------------------------------------


def _tool_root():
    here = Path(__file__).resolve()
    return next((p.parent for p in here.parents if p.name == "gen"), here.parent.parent)


def _load_module(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    name = f"_component_gate_runner_dep_{module}_{next(_LOAD_COUNTER)}"
    spec = importlib.util.spec_from_file_location(name, directory / f"{module}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class _Deps:
    """Loads each dependency afresh per run, on its first call."""

    def __init__(self, repo_root):
        self.repo_root = repo_root
        self.modules = {}

    def __call__(self, slug):
        if slug not in self.modules:
            self.modules[slug] = _load_module(slug, self.repo_root)
        return self.modules[slug]


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------


def _generated_test_ids(root, slug):
    ids = set()
    for path in (root / "specs" / "components" / slug / "acceptance").glob("*.md"):
        lines = path.read_text(encoding="utf-8").splitlines()
        if any(line.strip() == "Kind: generated-test" for line in lines):
            ids.add(path.stem)
    return ids


def _test_file_name(criterion_id):
    return f"test_{criterion_id.lower().replace('-', '_')}.py"


def _remove_stale_tests(root, slug):
    allowed = {_test_file_name(cid) for cid in _generated_test_ids(root, slug)}
    removed = []
    for path in sorted((root / "verification" / slug / "generated-test").glob("test_*.py")):
        if path.is_file() and path.name not in allowed:
            path.unlink()
            removed.append(f"verification/{slug}/generated-test/{path.name}")
    return removed


def _remove_changed_tests(root, slug, code_changes):
    prefix = f"verification/{slug}/generated-test/"
    removed = []
    for rel in code_changes:
        path = root / rel
        if rel.startswith(prefix) and path.exists():
            path.unlink()
            removed.append(rel)
    return removed


def _remove_reauthored_tests(root, slug, reauthor):
    for criterion_id in reauthor or []:
        path = root / "verification" / slug / "generated-test" / _test_file_name(criterion_id)
        if path.exists():
            path.unlink()


def _snapshot(root, slug):
    tmp = Path(tempfile.mkdtemp(prefix="hotdocs-gate-"))
    entries = []
    for name in ("gen", "verification"):
        src = root / name / slug
        existed = src.is_dir()
        if existed:
            shutil.copytree(src, tmp / name, symlinks=True)
        entries.append((name, existed))
    return tmp, entries


def _keep_failed_and_restore(root, slug, component_id, tmp, entries):
    failed = root / ".hotdocs" / "failed" / component_id
    if failed.exists():
        shutil.rmtree(failed)
    failed.mkdir(parents=True)
    for name, existed in entries:
        current = root / name / slug
        if current.exists():
            shutil.move(str(current), str(failed / name))
        if existed:
            shutil.copytree(tmp / name, current, symlinks=True)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------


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
        "removed_tests": [],
    }
    result.update(fields)
    return result


def _block_reason(attempts, report):
    outcome = _get(attempts[-1], "outcome")
    if outcome == "generation_failed":
        return "model_call_error"
    if outcome == "surface_failed":
        return "surface_check_failed"
    if outcome == "refused":
        return "refused"
    failed = [c for c in _get(report, "criteria") or [] if _get(c, "result") == "fail"]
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
    root = Path(repo_root)
    slug = component_id.removeprefix("comp-")
    deps = _Deps(repo_root)

    checker = deps("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(component_id, repo_root, model, seed, llm_backend, deps, sealed_key)

    key = checker.current_provenance_key(component_id, repo_root)
    check = checker.check_provenance(
        component_id,
        _get(key, "spec_bundle_hash"),
        _get(key, "gate_versions"),
        repo_root,
        _get(key, "spec_bundle_parts"),
    )
    short = (
        bool(_get(check, "hit"))
        and _get(_get(check, "verification_report"), "overall") == "pass"
        and _get(_get(check, "license_scan"), "blocked") is not True
    )
    if short and not reauthor:
        removed = _remove_stale_tests(root, slug)
        return _result(
            component_id,
            provenance_hit=True,
            verification=_get(check, "verification_report"),
            license_scan=_get(check, "license_scan"),
            secret_scan=_get(check, "secret_scan"),
            removed_tests=removed,
        )

    tmp, entries = _snapshot(root, slug)
    try:
        result = _run_miss(
            component_id, repo_root, root, slug, model, seed, llm_backend,
            retry_feedback, max_attempts, mode, allow_unisolated_exec,
            reauthor, allow_gaps, deps, key, check, short,
        )
        if result["blocked"]:
            _keep_failed_and_restore(root, slug, component_id, tmp, entries)
        return result
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _run_miss(
    component_id, repo_root, root, slug, model, seed, llm_backend,
    retry_feedback, max_attempts, mode, allow_unisolated_exec,
    reauthor, allow_gaps, deps, key, check, sent_on_hit,
):
    removed = _remove_stale_tests(root, slug)
    code_changes = _get(check, "code_changes") or []
    removed = sorted(removed + _remove_changed_tests(root, slug, code_changes))
    reason = "environment differs" if sent_on_hit else _get(check, "reason")

    _remove_reauthored_tests(root, slug, reauthor)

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
            removed_tests=removed,
        )

    spec_bundle_hash = _get(key, "spec_bundle_hash")
    code_prefix = f"gen/{slug}/"
    if reason in _REVERIFY_REASONS and not any(p.startswith(code_prefix) for p in code_changes):
        test_author, judge = deps("generation-loop").make_closures(
            model, seed, repo_root, llm_backend
        )
        report = deps("verifier-orchestrator").verify(
            component_id, repo_root, judge=judge, test_author=test_author
        )
        license_scan = deps("license-scanner").scan(component_id, repo_root)
        secret_scan = deps("secret-scanner").scan(repo_root)
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            manifest = json.loads(
                (root / "gen" / slug / ".provenance.json").read_text(encoding="utf-8")
            )
            generation_result = {
                "files": {},
                "spec_bundle_hash": spec_bundle_hash,
                "model": manifest.get("model_pin"),
                "prompt_version": manifest.get("prompt_version"),
                "retry_feedback": manifest.get("retry_feedback"),
            }
            for field, value in (manifest.get("generation") or {}).items():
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
                removed_tests=removed,
            )

    bundle = deps("spec-bundle-assembler").assemble(
        component_id, repo_root=repo_root, mode="cold"
    )

    def on_attempt(attempt, generation_result, verification_report):
        try:
            deps("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report,
                spec_bundle_hash, repo_root,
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

    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)

    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    report = _get(loop, "verification_report")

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

    blocked = not _get(loop, "passed")
    block_reason = _block_reason(attempts, report) if blocked else None
    model_call_error = (
        _get(generation_result, "model_call_error")
        if block_reason == "model_call_error"
        else None
    )
    return _result(
        component_id,
        blocked=blocked,
        block_reason=block_reason,
        model_call_error=model_call_error,
        surface_report=_get(loop, "surface_report"),
        verification=report,
        attempts=attempts,
        contradictions=contradictions,
        license_scan=license_scan,
        secret_scan=secret_scan,
        removed_tests=removed,
    )


def _run_sealed(component_id, repo_root, model, seed, llm_backend, deps, sealed_key):
    test_author, judge = deps("generation-loop").make_closures(
        model, seed, repo_root, llm_backend
    )
    report = deps("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )
    license_scan = deps("license-scanner").scan(component_id, repo_root)
    secret_scan = deps("secret-scanner").scan(repo_root)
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


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def _is_sealed(root, slug):
    text = (root / "specs" / "components" / slug / "component.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            name, _, value = line.partition(":")
            if name.strip() == "sealed" and value.strip().lower() == "true":
                return True
    return False


def _is_precondition_failure(exc):
    return any(cls.__name__ == "PreconditionFailure" for cls in type(exc).__mro__)


def _text_lines(result):
    lines = []
    if result["provenance_hit"]:
        status = "provenance hit"
    elif result["reverified"]:
        status = "reverified"
    elif result["blocked"]:
        status = result["block_reason"]
    else:
        status = "passed"
    lines.append(f"{result['component_id']}: {status}")
    for attempt in result["attempts"]:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    secret_scan = result["secret_scan"]
    lines.append(
        f"license_scan blocked: {json.dumps(to_json(_get(license_scan, 'blocked')))}"
    )
    lines.append(
        f"secret_scan flagged: {json.dumps(to_json(_get(secret_scan, 'flagged')))}"
    )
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
            if _get(criterion, "result") == "fail":
                detail = _get(criterion, "failure_detail")
                lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
                for field in ("expected", "actual"):
                    if _has(detail, field):
                        lines.append(f"  {field}: {repr(_get(detail, field))[:300]}")
        for finding in _get(report, "interface_drift_findings") or []:
            lines.append(f"interface drift: {finding}")
    if block_reason == "spec_contradiction":
        for gap in result["contradictions"]:
            lines.append(
                f"{_get(gap, 'criterion_id')}: contradiction: {_get(gap, 'missing')}"
            )
    mutation_error = _get(report, "mutation_error")
    if mutation_error is not None:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if score is not None and threshold is not None and score < threshold:
        lines.append(
            f"mutation: {score:.3f} ({_get(report, 'mutation_killed')}/"
            f"{_get(report, 'mutation_mutants')}) < {threshold:.2f}"
        )
        for survivor in _get(report, "mutation_survivors") or []:
            lines.append(f"  survived: {survivor}")
    if _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    for path in result["removed_tests"]:
        lines.append(f"removed {path}")
    return lines


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if not argv or argv[0] != "generate":
        return _usage_error("expected 'generate' as the first word")

    values = {}
    flags = set()
    positionals = []
    i = 1
    while i < len(argv):
        token = argv[i]
        i += 1
        name, eq, value = token.partition("=")
        if token in _BOOL_FLAGS:
            flags.add(token)
        elif name in _VALUE_FLAGS:
            if eq:
                values[name] = value
            elif i < len(argv):
                values[name] = argv[i]
                i += 1
            else:
                return _usage_error(f"{name} needs a value")
        elif token.startswith("-") or positionals:
            return _usage_error(f"unknown argument {token}")
        else:
            positionals.append(token)

    if not positionals:
        return _usage_error("missing <component-id>")
    component_id = positionals[0]
    model = values.get("--model")
    if not model:
        return _usage_error("missing --model")
    output_format = values.get("--format", "text")
    if output_format not in ("json", "text"):
        return _usage_error(f"invalid --format {output_format}")
    if "--mode" in values and values["--mode"] not in ("single", "agentic"):
        return _usage_error(f"invalid --mode {values['--mode']}")
    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        return _usage_error(f"--seed must be an integer: {values['--seed']}")
    max_attempts_flag = None
    if "--max-attempts" in values:
        try:
            max_attempts_flag = int(values["--max-attempts"])
        except ValueError:
            max_attempts_flag = 0
        if max_attempts_flag < 1:
            return _usage_error(
                f"--max-attempts must be an integer of at least 1: {values['--max-attempts']}"
            )

    root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()
    slug = component_id.removeprefix("comp-")
    if not component_id.startswith("comp-") or not (
        root / "specs" / "components" / slug / "component.md"
    ).is_file():
        return _usage_error(f"unknown component {component_id}")

    config_path = root / "hotdocs.toml"
    config = {}
    if config_path.is_file():
        with open(config_path, "rb") as handle:
            config = tomllib.load(handle).get("generate", {})
    if "max_attempts" in config:
        file_value = config["max_attempts"]
        if type(file_value) is not int or file_value < 1:
            return _usage_error(
                f"{config_path}: [generate] max_attempts must be an integer of at least 1"
            )
    if "mode" in config and config["mode"] not in ("single", "agentic"):
        return _usage_error(f"{config_path}: [generate] mode must be single or agentic")

    max_attempts = (
        max_attempts_flag if max_attempts_flag is not None else config.get("max_attempts", 3)
    )
    mode = values.get("--mode", config.get("mode", "single"))
    retry_feedback = (
        values["--retry-feedback"].split(",") if "--retry-feedback" in values else None
    )

    reauthor = None
    if "--reauthor" in values:
        reauthor = values["--reauthor"].split(",")
        if not all(reauthor):
            return _usage_error("--reauthor needs criterion ids")
        if _is_sealed(root, slug):
            return _usage_error(f"--reauthor does not apply to sealed {component_id}")
        criteria = _generated_test_ids(root, slug)
        for criterion_id in reauthor:
            if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id) or criterion_id not in criteria:
                return _usage_error(
                    f"{criterion_id} is not a generated-test criterion of {component_id}"
                )

    try:
        result = run_component_gates(
            component_id,
            root,
            model,
            seed,
            None,
            retry_feedback,
            max_attempts=max_attempts,
            mode=mode,
            allow_unisolated_exec="--allow-unisolated-exec" in flags,
            reauthor=reauthor,
            allow_gaps="--allow-gaps" in flags,
        )
    except Exception as exc:
        if _is_precondition_failure(exc):
            print(f"generate: {component_id}: {exc}", file=sys.stderr)
            return 1
        raise

    if output_format == "json":
        print(json.dumps(to_json(result)))
    else:
        for line in _text_lines(result):
            print(line)
    return 1 if result["blocked"] else 0
