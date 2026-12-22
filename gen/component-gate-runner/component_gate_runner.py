"""Component Gate Runner: runs one component through its gauntlet.

`run_component_gates` checks provenance, re-verifies or generates on a miss,
scans, records attempts and writes provenance, giving one
`ComponentPipelineResult` dict. `main` is `hotdocs generate`.
"""

from __future__ import annotations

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

_COUNTER = itertools.count()

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "spec_bundle_hash differs",
)

_BLOCK_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}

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
# Helpers


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _has(obj, key):
    if isinstance(obj, Mapping):
        return key in obj
    return hasattr(obj, key)


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


class _Loader:
    """Loads each dependency afresh per run, on its first use."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._modules = {}

    def get(self, slug):
        if slug not in self._modules:
            self._modules[slug] = self._load(slug)
        return self._modules[slug]

    def _load(self, slug):
        module = slug.replace("-", "_")
        directory = Path(self._repo_root) / "gen" / slug
        if not directory.is_dir():
            directory = _tool_root() / "gen" / slug
        path = directory / f"{module}.py"
        name = f"_component_gate_runner_{module}_{next(_COUNTER)}"
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod


def _slug(component_id):
    return component_id[len("comp-"):]


def _test_name(criterion_id):
    return f"test_{criterion_id.lower().replace('-', '_')}.py"


def _is_generated_test(path):
    if not path.is_file():
        return False
    return any(
        line.strip() == "Kind: generated-test"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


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


def _remove_stale_tests(root, slug):
    """R-GATE-015: delete generated tests no generated-test criterion asks for."""
    acceptance = root / "specs" / "components" / slug / "acceptance"
    wanted = set()
    if acceptance.is_dir():
        for path in acceptance.glob("*.md"):
            if _is_generated_test(path):
                wanted.add(_test_name(path.stem))
    test_dir = root / "verification" / slug / "generated-test"
    removed = []
    if test_dir.is_dir():
        for path in test_dir.iterdir():
            name = path.name
            if (
                path.is_file()
                and name.startswith("test_")
                and name.endswith(".py")
                and name not in wanted
            ):
                path.unlink()
                removed.append(f"verification/{slug}/generated-test/{name}")
    return sorted(removed)


def _delete_reauthored(root, slug, reauthor):
    """R-GATE-012: delete the tests of the criteria `reauthor` names."""
    for criterion_id in reauthor or []:
        path = root / "verification" / slug / "generated-test" / _test_name(criterion_id)
        if path.exists():
            path.unlink()


def _backup(root, slug, tmp):
    for name in ("gen", "verification"):
        source = root / name / slug
        if source.exists():
            shutil.copytree(source, tmp / name, symlinks=True)


def _move_and_restore(root, slug, component_id, tmp):
    """R-GATE-013: keep the failed run for inspection and put back the old files."""
    failed = root / ".hotdocs" / "failed" / component_id
    if failed.exists():
        shutil.rmtree(failed)
    failed.mkdir(parents=True)
    for name in ("gen", "verification"):
        current = root / name / slug
        if current.exists():
            shutil.copytree(current, failed / name, symlinks=True)
            shutil.rmtree(current)
        saved = tmp / name
        if saved.exists():
            shutil.copytree(saved, current, symlinks=True)


def _block_reason(loop_result):
    attempts = _get(loop_result, "attempts")
    outcome = _get(attempts[-1], "outcome")
    if outcome in _BLOCK_REASONS:
        return _BLOCK_REASONS[outcome]
    report = _get(loop_result, "verification_report")
    fails = [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]
    if fails and all(_get(c, "failure_origin") == "test" for c in fails):
        return "test_authoring_failed"
    return "verification_failed"


# ---------------------------------------------------------------------------
# Library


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
    loader = _Loader(repo_root)
    root = Path(repo_root)
    slug = _slug(component_id)

    checker = loader.get("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(loader, component_id, repo_root, model, seed, llm_backend, sealed_key)

    key = checker.current_provenance_key(component_id, repo_root)
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts
    )
    removed_tests = _remove_stale_tests(root, slug)

    short_circuit = (
        bool(_get(check, "hit"))
        and _get(_get(check, "verification_report"), "overall") == "pass"
        and _get(_get(check, "license_scan"), "blocked") is not True
    )
    if short_circuit and not reauthor:
        return _result(
            component_id,
            provenance_hit=True,
            verification=_get(check, "verification_report"),
            license_scan=_get(check, "license_scan"),
            secret_scan=_get(check, "secret_scan"),
            removed_tests=removed_tests,
        )
    reason = "environment differs" if short_circuit else _get(check, "reason")

    tmp = Path(tempfile.mkdtemp())
    try:
        _backup(root, slug, tmp)
        result = _run_miss(
            loader, component_id, repo_root, root, slug, model, seed, llm_backend,
            retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor,
            allow_gaps, key, reason, removed_tests,
        )
        if result["blocked"]:
            _move_and_restore(root, slug, component_id, tmp)
        return result
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _run_miss(
    loader, component_id, repo_root, root, slug, model, seed, llm_backend,
    retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor,
    allow_gaps, key, reason, removed_tests,
):
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")

    _delete_reauthored(root, slug, reauthor)

    try:
        contradictions = loader.get("spec-reviewer").open_contradictions(component_id, repo_root)
    except Exception:
        contradictions = []
    if contradictions and not allow_gaps:
        return _result(
            component_id,
            blocked=True,
            block_reason="spec_contradiction",
            contradictions=contradictions,
            removed_tests=removed_tests,
        )

    if reason in _REVERIFY_REASONS:
        test_author, judge = loader.get("generation-loop").make_closures(
            model, seed, repo_root, llm_backend
        )
        report = loader.get("verifier-orchestrator").verify(
            component_id, repo_root, judge=judge, test_author=test_author
        )
        license_scan = loader.get("license-scanner").scan(component_id, repo_root)
        secret_scan = loader.get("secret-scanner").scan(repo_root)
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
                "gate_versions": gate_versions,
                "spec_bundle_parts": spec_bundle_parts,
            }
            loader.get("provenance-writer").write_provenance(component_id, inputs, repo_root)
            return _result(
                component_id,
                reverified=True,
                verification=report,
                contradictions=contradictions,
                license_scan=license_scan,
                secret_scan=secret_scan,
                removed_tests=removed_tests,
            )

    bundle = loader.get("spec-bundle-assembler").assemble(
        component_id, repo_root=repo_root, mode="cold"
    )

    def on_attempt(attempt, generation_result, verification_report):
        try:
            loader.get("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report, spec_bundle_hash, repo_root
            )
        except Exception:
            pass

    loop_result = loader.get("generation-loop").run_attempts(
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
    license_scan = loader.get("license-scanner").scan(component_id, repo_root)
    secret_scan = loader.get("secret-scanner").scan(repo_root)

    attempts = _get(loop_result, "attempts")
    generation_result = _get(loop_result, "generation_result")
    report = _get(loop_result, "verification_report")
    surface_report = _get(loop_result, "surface_report")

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
            "gate_versions": gate_versions,
            "spec_bundle_parts": spec_bundle_parts,
        }
        loader.get("provenance-writer").write_provenance(component_id, inputs, repo_root)

    blocked = not _get(loop_result, "passed")
    block_reason = _block_reason(loop_result) if blocked else None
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
        surface_report=surface_report,
        verification=report,
        attempts=attempts,
        contradictions=contradictions,
        license_scan=license_scan,
        secret_scan=secret_scan,
        removed_tests=removed_tests,
    )


def _run_sealed(loader, component_id, repo_root, model, seed, llm_backend, sealed_key):
    owners = _get(sealed_key, "owners")
    source_path = _get(sealed_key, "source_path")
    source_hash = _get(sealed_key, "source_hash")
    verifier_version = _get(sealed_key, "verifier_version")

    test_author, judge = loader.get("generation-loop").make_closures(
        model, seed, repo_root, llm_backend
    )
    report = loader.get("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )
    license_scan = loader.get("license-scanner").scan(component_id, repo_root)
    secret_scan = loader.get("secret-scanner").scan(repo_root)
    inputs = {
        "component_id": component_id,
        "owners": owners,
        "source_path": source_path,
        "source_hash": source_hash,
        "verifier_version": verifier_version,
        "verification_report": report,
    }
    loader.get("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)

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
# JSON conversion (specs/architecture/json-values.md)


def to_json(value):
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
        items = [to_json(v) for v in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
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
# CLI


def _usage(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def _is_sealed(component_md):
    lines = component_md.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            if line.strip() == "sealed: true":
                return True
    return False


def _text_lines(result):
    component_id = result["component_id"]
    if result["provenance_hit"]:
        status = "provenance hit"
    elif result["reverified"]:
        status = "reverified"
    elif result["blocked"]:
        status = result["block_reason"]
    else:
        status = "passed"
    lines = [f"{component_id}: {status}"]
    for attempt in result["attempts"]:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    secret_scan = result["secret_scan"]
    lines.append(f"license_scan blocked: {json.dumps(to_json(_get(license_scan, 'blocked')))}")
    lines.append(f"secret_scan flagged: {json.dumps(to_json(_get(secret_scan, 'flagged')))}")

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
            if _has(detail, "expected"):
                lines.append(f"  expected: {repr(_get(detail, 'expected'))[:300]}")
            if _has(detail, "actual"):
                lines.append(f"  actual: {repr(_get(detail, 'actual'))[:300]}")
        for finding in _get(report, "interface_drift_findings") or []:
            lines.append(f"interface drift: {finding}")
    if block_reason == "spec_contradiction":
        for gap in result["contradictions"]:
            lines.append(
                f"{_get(gap, 'criterion_id')}: contradiction: {_get(gap, 'missing')}"
            )

    mutation_error = _get(report, "mutation_error")
    if mutation_error:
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
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] != "generate":
        return _usage("expected the first word generate")

    opts = {}
    flags = set()
    positional = []
    i = 1
    while i < len(args):
        token = args[i]
        if token.startswith("--"):
            name, eq, value = token.partition("=")
            if name in _VALUE_FLAGS:
                if not eq:
                    if i + 1 >= len(args):
                        return _usage(f"{name} needs a value")
                    i += 1
                    value = args[i]
                opts[name] = value
            elif token in _BOOL_FLAGS:
                flags.add(token)
            else:
                return _usage(f"unknown argument {token}")
        elif positional:
            return _usage(f"unknown argument {token}")
        else:
            positional.append(token)
        i += 1

    if not positional:
        return _usage("missing <component-id>")
    component_id = positional[0]
    if "--model" not in opts:
        return _usage("missing --model")
    repo_root = Path(opts.get("--repo-root", "."))
    slug = _slug(component_id)
    component_md = repo_root / "specs" / "components" / slug / "component.md"
    if not component_id.startswith("comp-") or not component_md.is_file():
        return _usage(f"unknown component {component_id}")

    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        return _usage(f"--seed must be an integer, not {opts['--seed']}")

    max_attempts = None
    if "--max-attempts" in opts:
        try:
            max_attempts = int(opts["--max-attempts"])
        except ValueError:
            return _usage("--max-attempts must be an integer of at least 1")
        if max_attempts < 1:
            return _usage("--max-attempts must be an integer of at least 1")

    fmt = opts.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage(f"invalid --format {fmt}")
    mode = opts.get("--mode")
    if mode is not None and mode not in ("single", "agentic"):
        return _usage(f"invalid --mode {mode}")

    toml_path = repo_root / "hotdocs.toml"
    table = {}
    if toml_path.is_file():
        with open(toml_path, "rb") as handle:
            table = tomllib.load(handle).get("generate", {})
    if "max_attempts" in table:
        value = table["max_attempts"]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            return _usage(f"invalid [generate] max_attempts in {toml_path}")
    if "mode" in table and table["mode"] not in ("single", "agentic"):
        return _usage(f"invalid [generate] mode in {toml_path}")
    if max_attempts is None:
        max_attempts = table.get("max_attempts", 3)
    if mode is None:
        mode = table.get("mode", "single")

    retry_feedback = None
    if "--retry-feedback" in opts:
        retry_feedback = opts["--retry-feedback"].split(",")

    reauthor = None
    if "--reauthor" in opts:
        ids = opts["--reauthor"].split(",")
        if any(not criterion_id for criterion_id in ids):
            return _usage("--reauthor needs criterion ids")
        if _is_sealed(component_md):
            return _usage(f"--reauthor does not apply to sealed {component_id}")
        acceptance = repo_root / "specs" / "components" / slug / "acceptance"
        for criterion_id in ids:
            if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id) or not _is_generated_test(
                acceptance / f"{criterion_id}.md"
            ):
                return _usage(
                    f"{criterion_id} is not a generated-test criterion of {component_id}"
                )
        reauthor = ids

    try:
        result = run_component_gates(
            component_id,
            repo_root,
            opts["--model"],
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
        if "PreconditionFailure" not in {cls.__name__ for cls in type(exc).__mro__}:
            raise
        print(f"generate: {component_id}: {exc}", file=sys.stderr)
        return 1

    if fmt == "json":
        print(json.dumps(to_json(result)))
    else:
        for line in _text_lines(result):
            print(line)
    return 1 if result["blocked"] else 0
