"""component-gate-runner: runs one component through its gates.

`run_component_gates` performs the provenance check and, on a miss, the
re-verification or generation, both scans, the attempt records and the
provenance write. `main` is the `hotdocs generate` command line.
"""

from __future__ import annotations

import dataclasses
import enum
import importlib.util
import json
import math
import re
import shutil
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from pathlib import Path, PurePath

_REVERIFY_REASONS = frozenset({
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "spec_bundle_hash differs",
    "tests differ",
    "records differ",
})
_REVERIFY_ONLY_REASONS = _REVERIFY_REASONS - {"spec_bundle_hash differs"}
_HIT_REASON = "environment differs"
_OUTCOME_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}
_VERIFICATION_REASONS = ("test_authoring_failed", "verification_failed", "reverify_failed")

_USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--allow-gaps] "
    "[--repo-root=<dir>] [--format=json|text] | hotdocs generate --reverify-only "
    "(<component-id>... | --all-stale) --model=<model-id> [--seed=<n>] "
    "[--reauthor=<AC-id>,...] [--allow-gaps] [--repo-root=<dir>] [--format=json|text]"
)
_VALUE_FLAGS = (
    "--model", "--seed", "--retry-feedback", "--reauthor", "--max-attempts",
    "--mode", "--repo-root", "--format",
)
_BOOL_FLAGS = ("--allow-unisolated-exec", "--allow-gaps", "--reverify-only", "--all-stale")
_MODES = ("single", "agentic")
_FORMATS = ("json", "text")
_CRITERION_ID = re.compile(r"AC-[A-Za-z0-9-]+")


# ---------------------------------------------------------------- helpers

def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _test_name(criterion_id):
    return "test_" + criterion_id.lower().replace("-", "_") + ".py"


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_dep(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    spec = importlib.util.spec_from_file_location(module, directory / f"{module}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module] = mod
    spec.loader.exec_module(mod)
    return mod


class _Deps:
    """Loads each dependency afresh for one run, on its first call."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._mods = {}

    def get(self, slug):
        if slug not in self._mods:
            self._mods[slug] = _load_dep(slug, self._repo_root)
        return self._mods[slug]


def _is_generated_test_file(path):
    if not path.is_file():
        return False
    lines = path.read_text(encoding="utf-8").splitlines()
    return any(line.strip() == "Kind: generated-test" for line in lines)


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
        "miss_reason": None,
        "notes": [],
    }
    result.update(fields)
    return result


def _is_short_circuit(check):
    return (
        bool(_get(check, "hit"))
        and _get(_get(check, "verification_report"), "overall") == "pass"
        and _get(_get(check, "license_scan"), "blocked") is not True
    )


def _remove_unasked_tests(root, slug):
    """R-GATE-015: delete generated tests no generated-test criterion asks for."""
    acceptance = root / "specs" / "components" / slug / "acceptance"
    wanted = {
        _test_name(p.stem)
        for p in acceptance.glob("*.md")
        if _is_generated_test_file(p)
    }
    removed = []
    test_dir = root / "verification" / slug / "generated-test"
    for path in sorted(test_dir.glob("test_*.py")):
        if path.is_file() and path.name not in wanted:
            path.unlink()
            removed.append(f"verification/{slug}/generated-test/{path.name}")
    return removed


def _remove_changed_tests(root, slug, code_changes):
    """R-GATE-016: delete generated tests check_provenance reports changed."""
    prefix = f"verification/{slug}/generated-test/"
    removed = []
    for rel in code_changes:
        path = root / rel
        if str(rel).startswith(prefix) and path.exists():
            path.unlink()
            removed.append(str(rel))
    return removed


def _delete_reauthored(root, slug, reauthor):
    """R-GATE-012: delete the tests of the criteria reauthor names."""
    test_dir = root / "verification" / slug / "generated-test"
    for criterion_id in reauthor:
        path = test_dir / _test_name(criterion_id)
        if path.exists():
            path.unlink()


def _backup(root, slug):
    tmp = Path(tempfile.mkdtemp(prefix="hotdocs-gate-"))
    for top in ("gen", "verification"):
        src = root / top / slug
        if src.is_dir():
            shutil.copytree(src, tmp / top, symlinks=True)
    return tmp


def _quarantine(root, slug, component_id, backup):
    """R-GATE-013: keep the failed run's files for inspection, restore the rest."""
    failed = root / ".hotdocs" / "failed" / component_id
    shutil.rmtree(failed, ignore_errors=True)
    failed.mkdir(parents=True)
    for top in ("gen", "verification"):
        current = root / top / slug
        if current.exists():
            shutil.move(str(current), str(failed / top))
        saved = backup / top
        if saved.is_dir():
            shutil.copytree(saved, current, symlinks=True)


def _verify_committed(component_id, repo_root, model, seed, llm_backend, deps):
    test_author, judge = deps.get("generation-loop").make_closures(
        model, seed, repo_root, llm_backend)
    report = deps.get("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author)
    license_scan = deps.get("license-scanner").scan(component_id, repo_root)
    secret_scan = deps.get("secret-scanner").scan(repo_root)
    return report, license_scan, secret_scan


def _block_reason(last_attempt, report):
    outcome = _get(last_attempt, "outcome")
    if outcome in _OUTCOME_REASONS:
        return _OUTCOME_REASONS[outcome]
    failed = [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]
    if failed and all(_get(c, "failure_origin") == "test" for c in failed):
        return "test_authoring_failed"
    return "verification_failed"


# ---------------------------------------------------------------- library

def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None, retry_feedback=None, *,
    max_attempts=3, mode="single", allow_unisolated_exec=False,
    reauthor=None, allow_gaps=False, reverify_only=False,
):
    deps = _Deps(repo_root)
    checker = deps.get("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(component_id, repo_root, model, seed, llm_backend,
                           sealed_key, deps, checker, reverify_only)

    root = Path(repo_root)
    slug = _slug(component_id)
    key = checker.current_provenance_key(component_id, repo_root)
    check = checker.check_provenance(
        component_id, _get(key, "spec_bundle_hash"), _get(key, "gate_versions"),
        repo_root, _get(key, "spec_bundle_parts"))
    short = _is_short_circuit(check)
    proceeds = not short or bool(reauthor)

    backup = _backup(root, slug) if reverify_only and proceeds else None
    removed = _remove_unasked_tests(root, slug)
    code_changes = _get(check, "code_changes") or []
    if not short:
        removed += _remove_changed_tests(root, slug, code_changes)
    removed.sort()

    if not proceeds:
        return _result(
            component_id,
            provenance_hit=True,
            verification=_get(check, "verification_report"),
            license_scan=_get(check, "license_scan"),
            secret_scan=_get(check, "secret_scan"),
            removed_tests=removed,
        )

    if backup is None:
        backup = _backup(root, slug)
    try:
        result = _run_miss(
            component_id, repo_root, root, slug, model, seed, llm_backend,
            retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor,
            allow_gaps, reverify_only, deps, key, check, short, code_changes, removed)
        if result["blocked"]:
            _quarantine(root, slug, component_id, backup)
        return result
    finally:
        shutil.rmtree(backup, ignore_errors=True)


def _run_sealed(component_id, repo_root, model, seed, llm_backend, sealed_key,
                deps, checker, reverify_only):
    if reverify_only:
        sealed_check = checker.check_sealed_provenance(component_id, repo_root)
        if _get(sealed_check, "hit"):
            return _result(
                component_id,
                provenance_hit=True,
                verification=_get(sealed_check, "verification_report"),
                license_scan=_get(sealed_check, "license_scan"),
                secret_scan=_get(sealed_check, "secret_scan"),
            )
    report, license_scan, secret_scan = _verify_committed(
        component_id, repo_root, model, seed, llm_backend, deps)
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


def _run_miss(component_id, repo_root, root, slug, model, seed, llm_backend,
              retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor,
              allow_gaps, reverify_only, deps, key, check, short, code_changes, removed):
    reason = _get(check, "reason")
    base = {
        "removed_tests": removed,
        "miss_reason": reason,
        "notes": _get(check, "notes") or [],
    }
    _delete_reauthored(root, slug, reauthor or [])

    try:
        contradictions = deps.get("spec-reviewer").open_contradictions(component_id, repo_root)
    except Exception:
        contradictions = []
    base["contradictions"] = contradictions
    if contradictions and not allow_gaps:
        return _result(component_id, blocked=True, block_reason="spec_contradiction", **base)

    spec_hash = _get(key, "spec_bundle_hash")
    effective = _HIT_REASON if short else reason
    allowed = _REVERIFY_ONLY_REASONS if reverify_only else _REVERIFY_REASONS
    gen_changed = any(str(p).startswith(f"gen/{slug}/") for p in code_changes)

    if effective in allowed and not gen_changed:
        report, license_scan, secret_scan = _verify_committed(
            component_id, repo_root, model, seed, llm_backend, deps)
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            manifest = json.loads(
                (root / "gen" / slug / ".provenance.json").read_text(encoding="utf-8"))
            generation_result = {
                "files": {},
                "spec_bundle_hash": spec_hash,
                "model": manifest.get("model_pin"),
                "prompt_version": manifest.get("prompt_version"),
                "retry_feedback": manifest.get("retry_feedback"),
            }
            generation_result.update({
                k: v for k, v in (manifest.get("generation") or {}).items()
                if k != "generator_version"
            })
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
            deps.get("provenance-writer").write_provenance(component_id, inputs, repo_root)
            return _result(
                component_id, reverified=True, verification=report,
                license_scan=license_scan, secret_scan=secret_scan, **base)
        if reverify_only:
            return _result(
                component_id, blocked=True, block_reason="reverify_failed",
                verification=report, license_scan=license_scan,
                secret_scan=secret_scan, **base)
    elif reverify_only:
        return _result(component_id, blocked=True, block_reason="reverify_refused", **base)

    bundle = deps.get("spec-bundle-assembler").assemble(
        component_id, repo_root=repo_root, mode="cold")

    def on_attempt(attempt, generation_result, verification_report):
        try:
            deps.get("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report, spec_hash, repo_root)
        except Exception:
            pass

    loop = deps.get("generation-loop").run_attempts(
        component_id, bundle, repo_root, model, mode=mode, max_attempts=max_attempts,
        retry_feedback=retry_feedback, seed=seed, llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt)
    license_scan = deps.get("license-scanner").scan(component_id, repo_root)
    secret_scan = deps.get("secret-scanner").scan(repo_root)

    attempts = _get(loop, "attempts")
    generation = _get(loop, "generation_result")
    report = _get(loop, "verification_report")
    surface = _get(loop, "surface_report")

    if _get(generation, "files") and report is not None:
        inputs = {
            "component_id": component_id,
            "generation_result": generation,
            "verification_report": report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": len(attempts),
            "attempt_history": attempts,
            "gate_versions": _get(key, "gate_versions"),
            "spec_bundle_parts": _get(key, "spec_bundle_parts"),
        }
        deps.get("provenance-writer").write_provenance(component_id, inputs, repo_root)

    common = dict(verification=report, surface_report=surface, attempts=attempts,
                  license_scan=license_scan, secret_scan=secret_scan, **base)
    if _get(loop, "passed"):
        return _result(component_id, **common)
    block_reason = _block_reason(attempts[-1], report)
    model_call_error = (
        _get(generation, "model_call_error") if block_reason == "model_call_error" else None)
    return _result(component_id, blocked=True, block_reason=block_reason,
                   model_call_error=model_call_error, **common)


# ---------------------------------------------------------------- JSON

def _to_json(value):
    try:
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
            return bytes(value).decode("utf-8", errors="replace")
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
    except Exception:
        return repr(value)


# ---------------------------------------------------------------- CLI

def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def _frontmatter(path):
    import yaml

    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), len(lines))
    data = yaml.safe_load("\n".join(lines[1:end]))
    return data if isinstance(data, dict) else {}


def _is_precondition_failure(exc):
    return any(cls.__name__ == "PreconditionFailure" for cls in type(exc).__mro__)


def _json_value(value):
    return json.dumps(_to_json(value))


def _text_lines(component_id, result):
    block_reason = _get(result, "block_reason")
    if _get(result, "provenance_hit"):
        status = "provenance hit"
    elif _get(result, "reverified"):
        status = "reverified"
    elif _get(result, "blocked"):
        status = block_reason
    else:
        status = "passed"
    lines = [f"{component_id}: {status}"]
    if block_reason == "reverify_refused":
        lines.append(f"miss: {_get(result, 'miss_reason')}")
        lines.append(f"run hotdocs generate {component_id} to regenerate it")
    for attempt in _get(result, "attempts") or []:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = _get(result, "license_scan")
    lines.append(f"license_scan blocked: {_json_value(_get(license_scan, 'blocked'))}")
    lines.append(
        f"secret_scan flagged: {_json_value(_get(_get(result, 'secret_scan'), 'flagged'))}")
    model_call_error = _get(result, "model_call_error")
    if model_call_error:
        lines.append(f"model_call_error: {_get(model_call_error, 'category')}: "
                     f"{_get(model_call_error, 'message')}")
    if block_reason == "surface_check_failed":
        for finding in _get(_get(result, "surface_report"), "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    report = _get(result, "verification")
    if block_reason in _VERIFICATION_REASONS:
        for criterion in _get(report, "criteria") or []:
            if _get(criterion, "result") != "fail":
                continue
            detail = _get(criterion, "failure_detail")
            lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
            for name in ("expected", "actual"):
                if _has(detail, name):
                    lines.append(f"  {name}: {repr(_get(detail, name))[:300]}")
        for finding in _get(report, "interface_drift_findings") or []:
            lines.append(f"interface drift: {finding}")
    if block_reason == "spec_contradiction":
        for gap in _get(result, "contradictions") or []:
            lines.append(f"{_get(gap, 'criterion_id')}: contradiction: {_get(gap, 'missing')}")
    mutation_error = _get(report, "mutation_error")
    if mutation_error:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if score is not None and threshold is not None and score < threshold:
        lines.append(f"mutation: {score:.3f} ({_get(report, 'mutation_killed')}/"
                     f"{_get(report, 'mutation_mutants')}) < {threshold:.2f}")
        for survivor in _get(report, "mutation_survivors") or []:
            lines.append(f"  survived: {survivor}")
    if _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    for path in _get(result, "removed_tests") or []:
        lines.append(f"removed {path}")
    for note in _get(result, "notes") or []:
        lines.append(f"note: {note}")
    return lines


def _print_result(component_id, result, fmt):
    if fmt == "json":
        print(json.dumps(_to_json(result)))
    else:
        print("\n".join(_text_lines(component_id, result)))


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if not argv or argv[0] != "generate":
        return _usage_error("the first word must be generate")

    values = {}
    flags = set()
    ids = []
    i = 1
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name in _VALUE_FLAGS:
            if not eq:
                if i + 1 >= len(argv):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = argv[i]
            values[name] = value
        elif token in _BOOL_FLAGS:
            flags.add(token)
        elif token.startswith("-"):
            return _usage_error(f"unknown argument {token}")
        else:
            ids.append(token)
        i += 1

    fmt = values.get("--format", "text")
    if fmt not in _FORMATS:
        return _usage_error(f"--format must be json or text, not {fmt}")
    if "--mode" in values and values["--mode"] not in _MODES:
        return _usage_error(f"--mode must be single or agentic, not {values['--mode']}")
    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        return _usage_error(f"--seed must be an integer, not {values['--seed']}")
    flag_max = None
    if "--max-attempts" in values:
        try:
            flag_max = int(values["--max-attempts"])
        except ValueError:
            flag_max = 0
        if flag_max < 1:
            return _usage_error(
                f"--max-attempts must be an integer of at least 1, not {values['--max-attempts']}")

    reverify_only = "--reverify-only" in flags
    all_stale = "--all-stale" in flags
    if reverify_only:
        for name in ("--retry-feedback", "--max-attempts", "--mode"):
            if name in values:
                return _usage_error(f"{name} does not apply with --reverify-only")
        if "--allow-unisolated-exec" in flags:
            return _usage_error("--allow-unisolated-exec does not apply with --reverify-only")
        if not ids and not all_stale:
            return _usage_error("--reverify-only needs a <component-id> or --all-stale")
        if ids and all_stale:
            return _usage_error("--reverify-only takes <component-id>s or --all-stale, not both")
    else:
        if all_stale:
            return _usage_error("--all-stale needs --reverify-only")
        if not ids:
            return _usage_error("missing <component-id>")
        if len(ids) > 1:
            return _usage_error("more than one <component-id> needs --reverify-only")
    if "--model" not in values:
        return _usage_error("missing --model")
    model = values["--model"]

    repo_root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()
    components = repo_root / "specs" / "components"
    if all_stale:
        ids = sorted(_frontmatter(p).get("id") for p in components.glob("*/component.md"))
    else:
        for component_id in ids:
            known = (component_id.startswith("comp-")
                     and (components / _slug(component_id) / "component.md").is_file())
            if not known:
                return _usage_error(f"unknown component {component_id}")

    toml_path = repo_root / "hotdocs.toml"
    file_values = {}
    if toml_path.is_file():
        file_values = tomllib.loads(toml_path.read_text(encoding="utf-8")).get("generate", {})
    if "max_attempts" in file_values:
        file_max = file_values["max_attempts"]
        if type(file_max) is not int or file_max < 1:
            return _usage_error(
                f"{toml_path}: [generate] max_attempts must be an integer of at least 1")
    if "mode" in file_values and file_values["mode"] not in _MODES:
        return _usage_error(f"{toml_path}: [generate] mode must be single or agentic")
    max_attempts = flag_max if flag_max is not None else file_values.get("max_attempts", 3)
    mode = values.get("--mode", file_values.get("mode", "single"))

    reauthor = None
    if "--reauthor" in values:
        reauthor = values["--reauthor"].split(",")
        if "" in reauthor:
            return _usage_error("--reauthor needs criterion ids")
        for component_id in ids:
            slug = _slug(component_id)
            if _frontmatter(components / slug / "component.md").get("sealed") is True:
                return _usage_error(f"--reauthor does not apply to sealed {component_id}")
            for criterion_id in reauthor:
                ok = (_CRITERION_ID.fullmatch(criterion_id) is not None
                      and _is_generated_test_file(
                          components / slug / "acceptance" / f"{criterion_id}.md"))
                if not ok:
                    return _usage_error(
                        f"{criterion_id} is not a generated-test criterion of {component_id}")

    allow_gaps = "--allow-gaps" in flags

    if not reverify_only:
        component_id = ids[0]
        retry_feedback = (values["--retry-feedback"].split(",")
                          if "--retry-feedback" in values else None)
        try:
            result = run_component_gates(
                component_id, repo_root, model, seed,
                retry_feedback=retry_feedback, max_attempts=max_attempts, mode=mode,
                allow_unisolated_exec="--allow-unisolated-exec" in flags,
                reauthor=reauthor, allow_gaps=allow_gaps)
        except Exception as exc:
            if not _is_precondition_failure(exc):
                raise
            print(f"generate: {component_id}: {exc}", file=sys.stderr)
            return 1
        _print_result(component_id, result, fmt)
        return 1 if _get(result, "blocked") else 0

    reverified = blocked = current = 0
    for component_id in ids:
        try:
            result = run_component_gates(
                component_id, repo_root, model, seed,
                reauthor=reauthor, allow_gaps=allow_gaps, reverify_only=True)
        except Exception as exc:
            if not _is_precondition_failure(exc):
                raise
            print(f"generate: {component_id}: {exc}", file=sys.stderr)
            blocked += 1
            continue
        if _get(result, "blocked"):
            blocked += 1
        elif _get(result, "provenance_hit"):
            current += 1
        else:
            reverified += 1
        if not (all_stale and _get(result, "provenance_hit")):
            _print_result(component_id, result, fmt)
    if all_stale:
        print(f"reverify-only: {reverified} reverified, {blocked} blocked, {current} current")
    return 1 if blocked else 0
