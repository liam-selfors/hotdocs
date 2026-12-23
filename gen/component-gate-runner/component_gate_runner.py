"""Component gate runner: runs one component through its gauntlet.

Provenance check, generation on a miss, verification, compliance scans and
provenance write, giving one ``ComponentPipelineResult`` dict; plus the
``hotdocs generate`` command line (``main``).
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
import uuid
from collections.abc import Mapping
from pathlib import Path, PurePath

__all__ = ["run_component_gates", "main"]

_REVERIFY_REASONS = frozenset({
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "spec_bundle_hash differs",
    "tests differ",
    "records differ",
})

_REVERIFY_ONLY_REASONS = frozenset({
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "tests differ",
    "records differ",
})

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


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if obj is None:
        return False
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _test_file_name(criterion_id):
    return "test_" + criterion_id.lower().replace("-", "_") + ".py"


def _tool_root():
    here = Path(__file__).resolve().parent
    for parent in (here, *here.parents):
        if parent.name == "gen":
            return parent.parent
    return here.parent


def _load_module(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module}.py"
    name = f"_cgr_{module}_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class _Deps:
    """Loads each dependency afresh per run, on its first call only."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._mods = {}

    def __call__(self, slug):
        if slug not in self._mods:
            self._mods[slug] = _load_module(slug, self._repo_root)
        return self._mods[slug]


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
    }
    result.update(fields)
    return result


def _has_kind_line(path):
    return any(
        line.strip() == "Kind: generated-test"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def _generated_test_ids(root, slug):
    directory = root / "specs" / "components" / slug / "acceptance"
    ids = set()
    if directory.is_dir():
        for path in directory.glob("*.md"):
            if path.is_file() and _has_kind_line(path):
                ids.add(path.stem)
    return ids


def _remove_orphan_tests(root, slug):
    keep = {_test_file_name(i) for i in _generated_test_ids(root, slug)}
    directory = root / "verification" / slug / "generated-test"
    removed = []
    if directory.is_dir():
        for path in sorted(directory.glob("test_*.py")):
            if path.is_file() and path.name not in keep:
                path.unlink()
                removed.append(f"verification/{slug}/generated-test/{path.name}")
    return removed


# ---------------------------------------------------------------------------
# R-GATE-013: keeping the last verified files
# ---------------------------------------------------------------------------

def _snapshot(root, slug):
    tmp = Path(tempfile.mkdtemp(prefix="cgr-keep-"))
    existed = {}
    for name in ("gen", "verification"):
        src = root / name / slug
        existed[name] = src.is_dir()
        if existed[name]:
            shutil.copytree(src, tmp / name, symlinks=True)
    return tmp, existed


def _move_and_restore(root, slug, component_id, snapshot):
    tmp, existed = snapshot
    failed = root / ".hotdocs" / "failed" / component_id
    if failed.exists():
        shutil.rmtree(failed)
    failed.mkdir(parents=True)
    for name in ("gen", "verification"):
        src = root / name / slug
        if src.is_dir():
            shutil.copytree(src, failed / name, symlinks=True)
    for name in ("gen", "verification"):
        src = root / name / slug
        if src.exists():
            shutil.rmtree(src)
        if existed[name]:
            shutil.copytree(tmp / name, src, symlinks=True)


# ---------------------------------------------------------------------------
# block reasons (R-GATE-004)
# ---------------------------------------------------------------------------

def _is_test_authoring_failure(report):
    failed = [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]
    return bool(failed) and all(_get(c, "failure_origin") == "test" for c in failed)


def _block_reason(outcome, report):
    if outcome == "generation_failed":
        return "model_call_error"
    if outcome == "surface_failed":
        return "surface_check_failed"
    if outcome == "refused":
        return "refused"
    if _is_test_authoring_failure(report):
        return "test_authoring_failed"
    return "verification_failed"


# ---------------------------------------------------------------------------
# library
# ---------------------------------------------------------------------------

def _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key,
                reverify_only):
    if reverify_only:
        sealed_check = deps("provenance-checker").check_sealed_provenance(component_id, repo_root)
        if _get(sealed_check, "hit") is True:
            return _result(
                component_id,
                provenance_hit=True,
                verification=_get(sealed_check, "verification_report"),
                license_scan=_get(sealed_check, "license_scan"),
                secret_scan=_get(sealed_check, "secret_scan"),
            )
    owners = _get(sealed_key, "owners")
    source_path = _get(sealed_key, "source_path")
    source_hash = _get(sealed_key, "source_hash")
    verifier_version = _get(sealed_key, "verifier_version")
    test_author, judge = deps("generation-loop").make_closures(model, seed, repo_root, llm_backend)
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
    blocked = _get(report, "overall") == "fail"
    return _result(
        component_id,
        blocked=blocked,
        block_reason="verification_failed" if blocked else None,
        verification=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


def _reverified_inputs(component_id, root, slug, spec_bundle_hash, gate_versions,
                       spec_bundle_parts, report, license_scan, secret_scan):
    manifest = json.loads((root / "gen" / slug / ".provenance.json").read_text(encoding="utf-8"))
    generation_result = {
        "files": {},
        "spec_bundle_hash": spec_bundle_hash,
        "model": manifest.get("model_pin"),
        "prompt_version": manifest.get("prompt_version"),
        "retry_feedback": manifest.get("retry_feedback"),
    }
    for name, value in (manifest.get("generation") or {}).items():
        if name != "generator_version":
            generation_result[name] = value
    return {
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


def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None, retry_feedback=None, *,
    max_attempts=3, mode="single", allow_unisolated_exec=False,
    reauthor=None, allow_gaps=False, reverify_only=False,
):
    deps = _Deps(repo_root)
    checker = deps("provenance-checker")
    sealed_key = checker.current_sealed_key(component_id, repo_root)
    if sealed_key is not None:
        return _run_sealed(deps, component_id, repo_root, model, seed, llm_backend,
                           sealed_key, reverify_only)

    root = Path(repo_root)
    slug = _slug(component_id)
    key = checker.current_provenance_key(component_id, repo_root)
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts)

    hit_report = _get(check, "verification_report")
    hit_license = _get(check, "license_scan")
    short = (
        bool(_get(check, "hit"))
        and _get(hit_report, "overall") == "pass"
        and _get(hit_license, "blocked") is not True
    )
    reauthoring = bool(reauthor)
    goes_on = (not short) or reauthoring
    reason = "environment differs" if short else _get(check, "reason")

    snapshot = None
    try:
        if reverify_only and goes_on:
            snapshot = _snapshot(root, slug)
        removed = _remove_orphan_tests(root, slug)
        if not goes_on:
            return _result(
                component_id,
                provenance_hit=True,
                verification=hit_report,
                license_scan=hit_license,
                secret_scan=_get(check, "secret_scan"),
                removed_tests=sorted(removed),
            )

        gen_changed = False
        for path in _get(check, "code_changes") or []:
            if path.startswith(f"verification/{slug}/generated-test/") and (root / path).exists():
                (root / path).unlink()
                removed.append(path)
            if path.startswith(f"gen/{slug}/"):
                gen_changed = True
        removed_tests = sorted(set(removed))

        if not reverify_only:
            snapshot = _snapshot(root, slug)

        if reauthoring:
            test_dir = root / "verification" / slug / "generated-test"
            for criterion_id in reauthor:
                target = test_dir / _test_file_name(criterion_id)
                if target.exists():
                    target.unlink()

        try:
            contradictions = deps("spec-reviewer").open_contradictions(component_id, repo_root)
        except Exception:
            contradictions = []

        base = {
            "removed_tests": removed_tests,
            "miss_reason": reason,
            "contradictions": contradictions,
        }

        def finish(result):
            if result["blocked"]:
                _move_and_restore(root, slug, component_id, snapshot)
            return result

        if contradictions and not allow_gaps:
            return finish(_result(component_id, blocked=True,
                                  block_reason="spec_contradiction", **base))

        allowed = _REVERIFY_ONLY_REASONS if reverify_only else _REVERIFY_REASONS
        eligible = (not gen_changed) and reason in allowed

        if eligible:
            test_author, judge = deps("generation-loop").make_closures(
                model, seed, repo_root, llm_backend)
            report = deps("verifier-orchestrator").verify(
                component_id, repo_root, judge=judge, test_author=test_author)
            license_scan = deps("license-scanner").scan(component_id, repo_root)
            secret_scan = deps("secret-scanner").scan(repo_root)
            if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
                inputs = _reverified_inputs(
                    component_id, root, slug, spec_bundle_hash, gate_versions,
                    spec_bundle_parts, report, license_scan, secret_scan)
                deps("provenance-writer").write_provenance(component_id, inputs, repo_root)
                return _result(component_id, reverified=True, verification=report,
                               license_scan=license_scan, secret_scan=secret_scan, **base)
            if reverify_only:
                return finish(_result(component_id, blocked=True,
                                      block_reason="reverify_failed", verification=report,
                                      license_scan=license_scan, secret_scan=secret_scan,
                                      **base))
        elif reverify_only:
            return finish(_result(component_id, blocked=True,
                                  block_reason="reverify_refused", **base))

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
            component_id, bundle, repo_root, model, mode=mode, max_attempts=max_attempts,
            retry_feedback=retry_feedback, seed=seed, llm_backend=llm_backend,
            allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt)

        license_scan = deps("license-scanner").scan(component_id, repo_root)
        secret_scan = deps("secret-scanner").scan(repo_root)

        attempts = _get(loop, "attempts")
        if attempts is None:
            attempts = []
        generation_result = _get(loop, "generation_result")
        report = _get(loop, "verification_report")
        surface_report = _get(loop, "surface_report")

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
            deps("provenance-writer").write_provenance(component_id, inputs, repo_root)

        blocked = not _get(loop, "passed")
        block_reason = None
        model_call_error = None
        if blocked:
            last = attempts[-1] if attempts else None
            block_reason = _block_reason(_get(last, "outcome"), report)
            if block_reason == "model_call_error":
                model_call_error = _get(generation_result, "model_call_error")

        return finish(_result(
            component_id,
            blocked=blocked,
            block_reason=block_reason,
            model_call_error=model_call_error,
            surface_report=surface_report,
            verification=report,
            attempts=attempts,
            license_scan=license_scan,
            secret_scan=secret_scan,
            **base,
        ))
    finally:
        if snapshot is not None:
            shutil.rmtree(snapshot[0], ignore_errors=True)


# ---------------------------------------------------------------------------
# JSON conversion (specs/architecture/json-values.md)
# ---------------------------------------------------------------------------

def to_json(value):
    try:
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
            return bytes(value).decode("utf-8", errors="replace")
        if isinstance(value, PurePath):
            return str(value)
        if isinstance(value, enum.Enum):
            return to_json(value.value)
        to_dict = getattr(value, "to_dict", None)
        if callable(to_dict):
            return to_json(to_dict())
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
        if hasattr(value, "__dict__"):
            return {
                k: to_json(v) for k, v in vars(value).items()
                if not k.startswith("_") and not callable(v)
            }
        return repr(value)
    except Exception:
        return repr(value)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _usage(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(_USAGE, file=sys.stderr)
    return 2


def _frontmatter(path):
    import yaml

    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            data = yaml.safe_load("\n".join(lines[1:i]))
            return data if isinstance(data, dict) else {}
    return {}


def _component_md(root, component_id):
    return root / "specs" / "components" / _slug(component_id) / "component.md"


def _status(result):
    if result["provenance_hit"]:
        return "provenance hit"
    if result["reverified"]:
        return "reverified"
    if result["blocked"]:
        return result["block_reason"]
    return "passed"


def _text_lines(result):
    component_id = result["component_id"]
    block_reason = result["block_reason"]
    lines = [f"{component_id}: {_status(result)}"]
    if block_reason == "reverify_refused":
        lines.append(f"miss: {result['miss_reason']}")
        lines.append(f"run hotdocs generate {component_id} to regenerate it")
    for attempt in result["attempts"] or []:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    secret_scan = result["secret_scan"]
    lic_blocked = None if license_scan is None else _get(license_scan, "blocked")
    sec_flagged = None if secret_scan is None else _get(secret_scan, "flagged")
    lines.append(f"license_scan blocked: {json.dumps(to_json(lic_blocked))}")
    lines.append(f"secret_scan flagged: {json.dumps(to_json(sec_flagged))}")
    error = result["model_call_error"]
    if error is not None:
        lines.append(f"model_call_error: {_get(error, 'category')}: {_get(error, 'message')}")
    if block_reason == "surface_check_failed":
        for finding in _get(result["surface_report"], "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    report = result["verification"]
    if block_reason in ("test_authoring_failed", "verification_failed", "reverify_failed"):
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
        for gap in result["contradictions"] or []:
            lines.append(f"{_get(gap, 'criterion_id')}: contradiction: {_get(gap, 'missing')}")
    mutation_error = _get(report, "mutation_error")
    if mutation_error is not None:
        lines.append(f"mutation_error: {mutation_error}")
    score = _get(report, "mutation_score")
    threshold = _get(report, "mutation_threshold")
    if score is not None and threshold is not None and score < threshold:
        lines.append(
            f"mutation: {score:.3f} ({_get(report, 'mutation_killed')}/"
            f"{_get(report, 'mutation_mutants')}) < {threshold:.2f}")
        for survivor in _get(report, "mutation_survivors") or []:
            lines.append(f"  survived: {survivor}")
    if license_scan is not None and _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    for path in result["removed_tests"] or []:
        lines.append(f"removed {path}")
    return lines


def _print_result(result, fmt):
    if fmt == "json":
        print(json.dumps(to_json(result)))
    else:
        for line in _text_lines(result):
            print(line)


def _is_precondition_failure(exc):
    return any(cls.__name__ == "PreconditionFailure" for cls in type(exc).__mro__)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if not argv or argv[0] != "generate":
        return _usage("expected first word 'generate'")

    opts = {}
    flags = set()
    positionals = []
    i = 1
    while i < len(argv):
        token = argv[i]
        if token.startswith("-"):
            name, eq, value = token.partition("=")
            if name in _VALUE_FLAGS:
                if not eq:
                    if i + 1 >= len(argv):
                        return _usage(f"{name} needs a value")
                    i += 1
                    value = argv[i]
                opts[name] = value
            elif name in _BOOL_FLAGS and not eq:
                flags.add(name)
            else:
                return _usage(f"unknown argument {token}")
        else:
            positionals.append(token)
        i += 1

    fmt = opts.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage(f"invalid --format {fmt}")

    reverify_only = "--reverify-only" in flags
    all_stale = "--all-stale" in flags
    if reverify_only:
        for name in ("--retry-feedback", "--max-attempts", "--mode"):
            if name in opts:
                return _usage(f"{name} does not apply with --reverify-only")
        if "--allow-unisolated-exec" in flags:
            return _usage("--allow-unisolated-exec does not apply with --reverify-only")
        if all_stale and positionals:
            return _usage("--reverify-only takes component ids or --all-stale, not both")
        if not all_stale and not positionals:
            return _usage("missing <component-id> or --all-stale")
    else:
        if all_stale:
            return _usage("--all-stale needs --reverify-only")
        if not positionals:
            return _usage("missing <component-id>")
        if len(positionals) > 1:
            return _usage("more than one <component-id> needs --reverify-only")

    model = opts.get("--model")
    if model is None:
        return _usage("missing --model")

    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        return _usage(f"--seed must be an integer: {opts.get('--seed')}")

    max_attempts_flag = None
    if "--max-attempts" in opts:
        try:
            max_attempts_flag = int(opts["--max-attempts"])
        except ValueError:
            return _usage("--max-attempts must be an integer of at least 1")
        if max_attempts_flag < 1:
            return _usage("--max-attempts must be an integer of at least 1")

    mode_flag = opts.get("--mode")
    if mode_flag is not None and mode_flag not in ("single", "agentic"):
        return _usage(f"invalid --mode {mode_flag}")

    repo_root = Path(opts.get("--repo-root", "."))

    for component_id in positionals:
        if not component_id.startswith("comp-") or not _component_md(repo_root, component_id).is_file():
            return _usage(f"unknown component {component_id}")

    toml_path = repo_root / "hotdocs.toml"
    table = {}
    if toml_path.is_file():
        try:
            with open(toml_path, "rb") as handle:
                data = tomllib.load(handle)
        except tomllib.TOMLDecodeError:
            return _usage(f"{toml_path}: not valid TOML")
        generate_table = data.get("generate")
        if isinstance(generate_table, dict):
            table = generate_table
    if "max_attempts" in table:
        value = table["max_attempts"]
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            return _usage(f"{toml_path}: [generate] max_attempts must be an integer of at least 1")
    if "mode" in table and table["mode"] not in ("single", "agentic"):
        return _usage(f"{toml_path}: [generate] mode must be single or agentic")

    max_attempts = max_attempts_flag if max_attempts_flag is not None else table.get("max_attempts", 3)
    mode = mode_flag if mode_flag is not None else table.get("mode", "single")

    if all_stale:
        components = []
        for path in (repo_root / "specs" / "components").glob("*/component.md"):
            component_id = _frontmatter(path).get("id")
            if isinstance(component_id, str):
                components.append(component_id)
        components = sorted(components)
    else:
        components = positionals

    reauthor = None
    if "--reauthor" in opts:
        entries = opts["--reauthor"].split(",")
        if any(not entry.strip() for entry in entries):
            return _usage("--reauthor needs criterion ids")
        reauthor = [entry.strip() for entry in entries]
        for component_id in components:
            md = _component_md(repo_root, component_id)
            if _frontmatter(md).get("sealed") is True:
                return _usage(f"--reauthor does not apply to sealed {component_id}")
            acceptance = md.parent / "acceptance"
            for criterion_id in reauthor:
                criterion = acceptance / f"{criterion_id}.md"
                if (
                    not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id)
                    or not criterion.is_file()
                    or not _has_kind_line(criterion)
                ):
                    return _usage(
                        f"{criterion_id} is not a generated-test criterion of {component_id}")

    allow_gaps = "--allow-gaps" in flags

    if not reverify_only:
        component_id = components[0]
        retry_feedback = None
        if "--retry-feedback" in opts:
            retry_feedback = opts["--retry-feedback"].split(",")
        try:
            result = run_component_gates(
                component_id, repo_root, model, seed, None, retry_feedback,
                max_attempts=max_attempts, mode=mode,
                allow_unisolated_exec="--allow-unisolated-exec" in flags,
                reauthor=reauthor, allow_gaps=allow_gaps)
        except Exception as exc:
            if not _is_precondition_failure(exc):
                raise
            print(f"generate: {component_id}: {exc}", file=sys.stderr)
            return 1
        _print_result(result, fmt)
        return 1 if result["blocked"] else 0

    reverified = blocked = current = 0
    for component_id in components:
        try:
            result = run_component_gates(
                component_id, repo_root, model, seed, None, None,
                reauthor=reauthor, allow_gaps=allow_gaps, reverify_only=True)
        except Exception as exc:
            if not _is_precondition_failure(exc):
                raise
            print(f"generate: {component_id}: {exc}", file=sys.stderr)
            blocked += 1
            continue
        if result["blocked"]:
            blocked += 1
        elif result["provenance_hit"]:
            current += 1
        else:
            reverified += 1
        if all_stale and result["provenance_hit"]:
            continue
        _print_result(result, fmt)
    if all_stale and fmt == "text":
        print(f"reverify-only: {reverified} reverified, {blocked} blocked, {current} current")
    return 1 if blocked else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
