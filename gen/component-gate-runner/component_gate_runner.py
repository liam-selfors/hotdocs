"""Component gate runner: one component through its gauntlet (`hotdocs generate`)."""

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

USAGE = (
    "usage: hotdocs generate <component-id> --model=<model-id> [--seed=<n>] "
    "[--retry-feedback=<R-id>,...] [--reauthor=<AC-id>,...] [--max-attempts=<n>] "
    "[--mode=single|agentic] [--allow-unisolated-exec] [--allow-gaps] "
    "[--repo-root=<dir>] [--format=json|text]"
)

_VALUE_FLAGS = (
    "--model", "--seed", "--retry-feedback", "--reauthor", "--max-attempts",
    "--mode", "--repo-root", "--format",
)
_SWITCHES = ("--allow-unisolated-exec", "--allow-gaps")
_MODES = ("single", "agentic")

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


# ---------------------------------------------------------------------------
# Helpers


def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def _tool_root():
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        if candidate.name == "gen":
            return candidate.parent
    return None


def _load(slug, repo_root):
    module_name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    spec = importlib.util.spec_from_file_location(module_name, base / f"{module_name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _to_json(value):
    """Convert a value to plain JSON values (specs/architecture/json-values.md)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): _to_json(v) for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(
            (_to_json(v) for v in value), key=lambda item: json.dumps(item, sort_keys=True)
        )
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
        return {
            k: _to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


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


def _block_reason(attempt, report):
    outcome = _get(attempt, "outcome")
    if outcome in _OUTCOME_REASONS:
        return _OUTCOME_REASONS[outcome]
    failed = [c for c in (_get(report, "criteria") or []) if _get(c, "result") == "fail"]
    if failed and all(_get(c, "failure_origin") == "test" for c in failed):
        return "test_authoring_failed"
    return "verification_failed"


def _reverify(dep, component_id, repo_root, model, seed, llm_backend):
    test_author, judge = dep("generation-loop").make_closures(model, seed, repo_root, llm_backend)
    report = dep("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )
    license_scan = dep("license-scanner").scan(component_id, repo_root)
    secret_scan = dep("secret-scanner").scan(repo_root)
    return report, license_scan, secret_scan


def _run_sealed(dep, component_id, repo_root, model, seed, llm_backend, sealed):
    values = {
        "component_id": component_id,
        "owners": _get(sealed, "owners"),
        "source_path": _get(sealed, "source_path"),
        "source_hash": _get(sealed, "source_hash"),
        "verifier_version": _get(sealed, "verifier_version"),
    }
    report, license_scan, secret_scan = _reverify(
        dep, component_id, repo_root, model, seed, llm_backend
    )
    dep("provenance-writer").write_sealed_provenance(
        component_id, {**values, "verification_report": report}, repo_root
    )
    blocked = _get(report, "overall") == "fail"
    return _result(
        component_id,
        blocked=blocked,
        block_reason="verification_failed" if blocked else None,
        verification=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


def _keep_failed(root, component_id, dirs, tmp):
    failed = root / ".hotdocs" / "failed" / component_id
    shutil.rmtree(failed, ignore_errors=True)
    failed.mkdir(parents=True)
    for name, directory in dirs:
        if directory.exists():
            shutil.move(str(directory), str(failed / name))
        if (tmp / name).exists():
            shutil.copytree(tmp / name, directory, symlinks=True)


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
    loaded = {}

    def dep(slug):
        if slug not in loaded:
            loaded[slug] = _load(slug, repo_root)
        return loaded[slug]

    checker = dep("provenance-checker")
    sealed = checker.current_sealed_key(component_id, repo_root)
    if sealed is not None:
        return _run_sealed(dep, component_id, repo_root, model, seed, llm_backend, sealed)

    key = checker.current_provenance_key(component_id, repo_root)
    bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, bundle_hash, gate_versions, repo_root, bundle_parts
    )
    hit_report = _get(check, "verification_report")
    hit_license = _get(check, "license_scan")
    short = (
        bool(_get(check, "hit"))
        and _get(hit_report, "overall") == "pass"
        and _get(hit_license, "blocked") is not True
    )
    if short and not reauthor:
        return _result(
            component_id,
            provenance_hit=True,
            verification=hit_report,
            license_scan=hit_license,
            secret_scan=_get(check, "secret_scan"),
        )
    reverify = short or _get(check, "reason") in _REVERIFY_REASONS

    slug = component_id.removeprefix("comp-")
    root = Path(repo_root)
    dirs = (("gen", root / "gen" / slug), ("verification", root / "verification" / slug))
    tmp = Path(tempfile.mkdtemp())
    try:
        for name, directory in dirs:
            if directory.exists():
                shutil.copytree(directory, tmp / name, symlinks=True)
        result = _run_miss(
            dep, component_id, repo_root, root, slug, model, seed, llm_backend,
            retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor,
            allow_gaps, reverify, bundle_hash, gate_versions, bundle_parts,
        )
        if result["blocked"]:
            _keep_failed(root, component_id, dirs, tmp)
        return result
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _run_miss(
    dep, component_id, repo_root, root, slug, model, seed, llm_backend,
    retry_feedback, max_attempts, mode, allow_unisolated_exec, reauthor,
    allow_gaps, reverify, bundle_hash, gate_versions, bundle_parts,
):
    for criterion_id in reauthor or ():
        name = criterion_id.lower().replace("-", "_")
        (root / "verification" / slug / "generated-test" / f"test_{name}.py").unlink(
            missing_ok=True
        )

    try:
        contradictions = dep("spec-reviewer").open_contradictions(component_id, repo_root)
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
        report, license_scan, secret_scan = _reverify(
            dep, component_id, repo_root, model, seed, llm_backend
        )
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            manifest = json.loads(
                (root / "gen" / slug / ".provenance.json").read_text(encoding="utf-8")
            )
            generation_result = {
                "files": {},
                "spec_bundle_hash": bundle_hash,
                "model": manifest.get("model_pin"),
                "prompt_version": manifest.get("prompt_version"),
                "retry_feedback": manifest.get("retry_feedback"),
            }
            generation_result.update(
                {
                    k: v
                    for k, v in manifest.get("generation", {}).items()
                    if k != "generator_version"
                }
            )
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
                "spec_bundle_parts": bundle_parts,
            }
            dep("provenance-writer").write_provenance(component_id, inputs, repo_root)
            return _result(
                component_id,
                reverified=True,
                verification=report,
                contradictions=contradictions,
                license_scan=license_scan,
                secret_scan=secret_scan,
            )

    bundle = dep("spec-bundle-assembler").assemble(component_id, repo_root=repo_root, mode="cold")

    def on_attempt(attempt, generation_result, verification_report):
        try:
            dep("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report, bundle_hash, repo_root
            )
        except Exception:
            pass

    loop = dep("generation-loop").run_attempts(
        component_id, bundle, repo_root, model,
        mode=mode, max_attempts=max_attempts, retry_feedback=retry_feedback,
        seed=seed, llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt,
    )
    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    report = _get(loop, "verification_report")

    license_scan = dep("license-scanner").scan(component_id, repo_root)
    secret_scan = dep("secret-scanner").scan(repo_root)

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
            "spec_bundle_parts": bundle_parts,
        }
        dep("provenance-writer").write_provenance(component_id, inputs, repo_root)

    block_reason = None if _get(loop, "passed") else _block_reason(attempts[-1], report)
    return _result(
        component_id,
        blocked=block_reason is not None,
        block_reason=block_reason,
        model_call_error=(
            _get(generation_result, "model_call_error")
            if block_reason == "model_call_error"
            else None
        ),
        surface_report=_get(loop, "surface_report"),
        verification=report,
        attempts=attempts,
        contradictions=contradictions,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


# ---------------------------------------------------------------------------
# CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _positive_int(text):
    try:
        return int(text) >= 1
    except ValueError:
        return False


def _is_sealed(component_md):
    match = re.match(r"---\n(.*?)\n---", component_md.read_text(encoding="utf-8"), re.S)
    return bool(match and re.search(r"^sealed:\s*true\s*$", match.group(1), re.M))


def _is_generated_test(path):
    return path.is_file() and any(
        line.strip() == "Kind: generated-test"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def _text_lines(component_id, result):
    blocked = _get(result, "blocked")
    block_reason = _get(result, "block_reason")
    if _get(result, "provenance_hit"):
        status = "provenance hit"
    elif _get(result, "reverified"):
        status = "reverified"
    else:
        status = block_reason if blocked else "passed"
    lines = [f"{component_id}: {status}"]
    for attempt in _get(result, "attempts") or []:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = _get(result, "license_scan")
    secret_scan = _get(result, "secret_scan")
    lines.append(f"license_scan blocked: {json.dumps(_get(license_scan, 'blocked'))}")
    lines.append(f"secret_scan flagged: {json.dumps(_get(secret_scan, 'flagged'))}")
    error = _get(result, "model_call_error")
    if error:
        lines.append(f"model_call_error: {_get(error, 'category')}: {_get(error, 'message')}")
    if block_reason == "surface_check_failed":
        for finding in _get(_get(result, "surface_report"), "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    report = _get(result, "verification")
    if block_reason in ("test_authoring_failed", "verification_failed"):
        for criterion in _get(report, "criteria") or []:
            if _get(criterion, "result") != "fail":
                continue
            detail = _get(criterion, "failure_detail")
            lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
            for field in ("expected", "actual"):
                if _has(detail, field):
                    lines.append(f"  {field}: {repr(_get(detail, field))[:300]}")
        for finding in _get(report, "interface_drift_findings") or []:
            lines.append(f"interface drift: {finding}")
    if block_reason == "spec_contradiction":
        for gap in _get(result, "contradictions") or []:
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
    return lines


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if not args or args[0] != "generate":
        return _usage_error("the first word must be generate")

    opts, switches, positionals = {}, set(), []
    i = 1
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in _VALUE_FLAGS:
            if not eq:
                if i + 1 == len(args):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = args[i]
            opts[name] = value
        elif token in _SWITCHES:
            switches.add(token)
        elif token.startswith("-") or positionals:
            return _usage_error(f"unknown argument {token}")
        else:
            positionals.append(token)
        i += 1

    if not positionals:
        return _usage_error("missing <component-id>")
    component_id = positionals[0]
    if "--model" not in opts:
        return _usage_error("missing --model")
    fmt = opts.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format {fmt}")
    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        return _usage_error(f"--seed must be an integer, not {opts['--seed']}")
    max_flag = opts.get("--max-attempts")
    if max_flag is not None and not _positive_int(max_flag):
        return _usage_error(f"--max-attempts must be an integer of at least 1, not {max_flag}")
    mode_flag = opts.get("--mode")
    if mode_flag is not None and mode_flag not in _MODES:
        return _usage_error(f"invalid --mode {mode_flag}")

    repo_root = Path(opts.get("--repo-root", "."))
    slug = component_id.removeprefix("comp-")
    component_md = repo_root / "specs" / "components" / slug / "component.md"
    if not component_md.is_file():
        return _usage_error(f"unknown component {component_id}")

    toml_path = repo_root / "hotdocs.toml"
    table = (
        tomllib.loads(toml_path.read_text(encoding="utf-8")).get("generate", {})
        if toml_path.is_file()
        else {}
    )
    if "max_attempts" in table and (
        type(table["max_attempts"]) is not int or table["max_attempts"] < 1
    ):
        return _usage_error(
            f"{toml_path}: [generate] max_attempts must be an integer of at least 1"
        )
    if "mode" in table and table["mode"] not in _MODES:
        return _usage_error(f"{toml_path}: [generate] mode must be single or agentic")
    max_attempts = int(max_flag) if max_flag is not None else table.get("max_attempts", 3)
    mode = mode_flag if mode_flag is not None else table.get("mode", "single")

    reauthor = None
    if "--reauthor" in opts:
        reauthor = opts["--reauthor"].split(",")
        if not all(reauthor):
            return _usage_error("--reauthor needs criterion ids")
        if _is_sealed(component_md):
            return _usage_error(f"--reauthor does not apply to sealed {component_id}")
        acceptance = repo_root / "specs" / "components" / slug / "acceptance"
        for criterion_id in reauthor:
            if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id) or not _is_generated_test(
                acceptance / f"{criterion_id}.md"
            ):
                return _usage_error(
                    f"{criterion_id} is not a generated-test criterion of {component_id}"
                )

    retry_feedback = (
        opts["--retry-feedback"].split(",") if "--retry-feedback" in opts else None
    )

    try:
        result = run_component_gates(
            component_id,
            repo_root,
            opts["--model"],
            seed=seed,
            retry_feedback=retry_feedback,
            max_attempts=max_attempts,
            mode=mode,
            allow_unisolated_exec="--allow-unisolated-exec" in switches,
            reauthor=reauthor,
            allow_gaps="--allow-gaps" in switches,
        )
    except Exception as exc:
        if type(exc).__name__ != "PreconditionFailure":
            raise
        print(f"generate: {component_id}: {exc}", file=sys.stderr)
        return 1

    if fmt == "json":
        print(json.dumps(_to_json(result)))
    else:
        print("\n".join(_text_lines(component_id, result)))
    return 1 if _get(result, "blocked") else 0
