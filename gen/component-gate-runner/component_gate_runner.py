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
_REVERIFY_ONLY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
    "tests differ",
    "records differ",
)

_LOAD_COUNTER = itertools.count()


# ---------------------------------------------------------------- helpers


def _get(obj, name, default=None):
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _has(obj, name):
    if isinstance(obj, Mapping):
        return name in obj
    return hasattr(obj, name)


def _to_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): _to_json(v)
            for k, v in value.items()
        }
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
        return {
            f.name: _to_json(getattr(value, f.name))
            for f in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            k: _to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _tool_root():
    here = Path(__file__).resolve().parent
    for candidate in (here, *here.parents):
        if candidate.name == "gen":
            return candidate.parent


class _Deps:
    """Loads each dependency afresh for one run, on its first call."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._modules = {}

    def get(self, slug):
        if slug not in self._modules:
            self._modules[slug] = _load_dep(slug, self._repo_root)
        return self._modules[slug]


def _load_dep(slug, repo_root):
    module = slug.replace("-", "_")
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module}.py"
    name = f"_component_gate_runner_dep_{module}_{next(_LOAD_COUNTER)}"
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _test_name(criterion_id):
    return f"test_{criterion_id.lower().replace('-', '_')}.py"


def _is_generated_test_file(path):
    return path.is_file() and any(
        line.strip() == "Kind: generated-test"
        for line in path.read_text(encoding="utf-8").splitlines()
    )


def _generated_test_ids(root, slug):
    acceptance = root / "specs" / "components" / slug / "acceptance"
    return [md.stem for md in acceptance.glob("*.md") if _is_generated_test_file(md)]


def _remove_unasked_tests(root, slug):
    test_dir = root / "verification" / slug / "generated-test"
    wanted = {
        cid.lower().replace("-", "_") for cid in _generated_test_ids(root, slug)
    }
    removed = []
    for path in sorted(test_dir.glob("test_*.py")):
        if path.name[len("test_"):-len(".py")] not in wanted:
            path.unlink()
            removed.append(f"verification/{slug}/generated-test/{path.name}")
    return removed


def _snapshot(root, slug):
    tmp = Path(tempfile.mkdtemp(prefix="hotdocs-gate-"))
    existed = {}
    for top in ("gen", "verification"):
        src = root / top / slug
        existed[top] = src.is_dir()
        if existed[top]:
            shutil.copytree(src, tmp / top, symlinks=True)
    return tmp, existed


def _move_and_restore(root, slug, component_id, snapshot):
    tmp, existed = snapshot
    failed = root / ".hotdocs" / "failed" / component_id
    if failed.exists():
        shutil.rmtree(failed)
    failed.mkdir(parents=True)
    for top in ("gen", "verification"):
        current = root / top / slug
        if current.exists():
            shutil.copytree(current, failed / top, symlinks=True)
            shutil.rmtree(current)
        if existed[top]:
            shutil.copytree(tmp / top, current, symlinks=True)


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


def _verify_with_closures(deps, component_id, repo_root, model, seed, llm_backend):
    test_author, judge = deps.get("generation-loop").make_closures(
        model, seed, repo_root, llm_backend
    )
    return deps.get("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )


def _scans(deps, component_id, repo_root):
    license_scan = deps.get("license-scanner").scan(component_id, repo_root)
    secret_scan = deps.get("secret-scanner").scan(repo_root)
    return license_scan, secret_scan


# ---------------------------------------------------------------- library


def run_component_gates(
    component_id, repo_root, model, seed=0, llm_backend=None, retry_feedback=None, *,
    max_attempts=3, mode="single", allow_unisolated_exec=False,
    reauthor=None, allow_gaps=False, reverify_only=False,
):
    root = Path(repo_root)
    slug = _slug(component_id)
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
    hit = bool(_get(check, "hit"))
    reason = _get(check, "reason")
    short = (
        hit
        and _get(_get(check, "verification_report"), "overall") == "pass"
        and _get(_get(check, "license_scan"), "blocked") is not True
    )
    sent_on = short and bool(reauthor)
    stops = short and not sent_on

    snapshot = None
    try:
        if reverify_only and not stops:
            snapshot = _snapshot(root, slug)
        removed = _remove_unasked_tests(root, slug)
        if stops:
            return _result(
                component_id,
                provenance_hit=True,
                verification=_get(check, "verification_report"),
                license_scan=_get(check, "license_scan"),
                secret_scan=_get(check, "secret_scan"),
                removed_tests=sorted(removed),
            )

        gen_changed = False
        if not short:
            changes = _get(check, "code_changes") or []
            test_prefix = f"verification/{slug}/generated-test/"
            for change in changes:
                if change.startswith(test_prefix) and (root / change).exists():
                    (root / change).unlink()
                    removed.append(change)
            gen_changed = any(c.startswith(f"gen/{slug}/") for c in changes)
        removed.sort()

        if snapshot is None:
            snapshot = _snapshot(root, slug)

        test_dir = root / "verification" / slug / "generated-test"
        for criterion_id in reauthor or []:
            path = test_dir / _test_name(criterion_id)
            if path.exists():
                path.unlink()

        result = _run_miss(
            deps, component_id, repo_root, model, seed, llm_backend, retry_feedback,
            max_attempts, mode, allow_unisolated_exec, allow_gaps, reverify_only,
            key, reason, sent_on, gen_changed, removed,
        )
        if result["blocked"]:
            _move_and_restore(root, slug, component_id, snapshot)
        return result
    finally:
        if snapshot is not None:
            shutil.rmtree(snapshot[0], ignore_errors=True)


def _run_miss(
    deps, component_id, repo_root, model, seed, llm_backend, retry_feedback,
    max_attempts, mode, allow_unisolated_exec, allow_gaps, reverify_only,
    key, reason, sent_on, gen_changed, removed,
):
    try:
        contradictions = deps.get("spec-reviewer").open_contradictions(component_id, repo_root)
    except Exception:
        contradictions = []
    if contradictions and not allow_gaps:
        return _result(
            component_id, blocked=True, block_reason="spec_contradiction",
            contradictions=contradictions, removed_tests=removed, miss_reason=reason,
        )

    reasons = _REVERIFY_ONLY_REASONS if reverify_only else _REVERIFY_REASONS
    eligible = sent_on or (reason in reasons and not gen_changed)
    if eligible:
        report = _verify_with_closures(deps, component_id, repo_root, model, seed, llm_backend)
        license_scan, secret_scan = _scans(deps, component_id, repo_root)
        if _get(report, "overall") == "pass" and _get(license_scan, "blocked") is not True:
            _write_reverified(deps, component_id, repo_root, key, report, license_scan, secret_scan)
            return _result(
                component_id, reverified=True, verification=report,
                contradictions=contradictions, license_scan=license_scan,
                secret_scan=secret_scan, removed_tests=removed, miss_reason=reason,
            )
        if reverify_only:
            return _result(
                component_id, blocked=True, block_reason="reverify_failed",
                verification=report, contradictions=contradictions,
                license_scan=license_scan, secret_scan=secret_scan,
                removed_tests=removed, miss_reason=reason,
            )
    elif reverify_only:
        return _result(
            component_id, blocked=True, block_reason="reverify_refused",
            contradictions=contradictions, removed_tests=removed, miss_reason=reason,
        )

    spec_bundle_hash = _get(key, "spec_bundle_hash")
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
        component_id, bundle, repo_root, model, mode=mode, max_attempts=max_attempts,
        retry_feedback=retry_feedback, seed=seed, llm_backend=llm_backend,
        allow_unisolated_exec=allow_unisolated_exec, on_attempt=on_attempt,
    )
    license_scan, secret_scan = _scans(deps, component_id, repo_root)

    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    verification_report = _get(loop, "verification_report")
    surface_report = _get(loop, "surface_report")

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
            "gate_versions": _get(key, "gate_versions"),
            "spec_bundle_parts": _get(key, "spec_bundle_parts"),
        }
        deps.get("provenance-writer").write_provenance(component_id, inputs, repo_root)

    blocked = not _get(loop, "passed")
    block_reason = None
    model_call_error = None
    if blocked:
        outcome = _get(attempts[-1], "outcome")
        if outcome == "generation_failed":
            block_reason = "model_call_error"
            model_call_error = _get(generation_result, "model_call_error")
        elif outcome == "surface_failed":
            block_reason = "surface_check_failed"
        elif outcome == "refused":
            block_reason = "refused"
        else:
            failed = [
                c for c in (_get(verification_report, "criteria") or [])
                if _get(c, "result") == "fail"
            ]
            if failed and all(_get(c, "failure_origin") == "test" for c in failed):
                block_reason = "test_authoring_failed"
            else:
                block_reason = "verification_failed"

    return _result(
        component_id, blocked=blocked, block_reason=block_reason,
        model_call_error=model_call_error, surface_report=surface_report,
        verification=verification_report, attempts=attempts,
        contradictions=contradictions, license_scan=license_scan,
        secret_scan=secret_scan, removed_tests=removed, miss_reason=reason,
    )


def _write_reverified(deps, component_id, repo_root, key, report, license_scan, secret_scan):
    manifest_path = Path(repo_root) / "gen" / _slug(component_id) / ".provenance.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    generation_result = {
        "files": {},
        "spec_bundle_hash": _get(key, "spec_bundle_hash"),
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
    deps.get("provenance-writer").write_provenance(component_id, inputs, repo_root)


def _run_sealed(deps, component_id, repo_root, model, seed, llm_backend, sealed_key):
    owners = _get(sealed_key, "owners")
    source_path = _get(sealed_key, "source_path")
    source_hash = _get(sealed_key, "source_hash")
    verifier_version = _get(sealed_key, "verifier_version")
    report = _verify_with_closures(deps, component_id, repo_root, model, seed, llm_backend)
    license_scan, secret_scan = _scans(deps, component_id, repo_root)
    inputs = {
        "component_id": component_id,
        "owners": owners,
        "source_path": source_path,
        "source_hash": source_hash,
        "verifier_version": verifier_version,
        "verification_report": report,
    }
    deps.get("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)
    blocked = _get(report, "overall") == "fail"
    return _result(
        component_id, blocked=blocked,
        block_reason="verification_failed" if blocked else None,
        verification=report, license_scan=license_scan, secret_scan=secret_scan,
    )


# ---------------------------------------------------------------- CLI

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


class _UsageError(Exception):
    pass


def _frontmatter(path):
    import yaml

    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}
    body = text[3:].split("\n---", 1)[0]
    return yaml.safe_load(body) or {}


def _parse(argv, ):
    if not argv or argv[0] != "generate":
        raise _UsageError("the first word must be generate")
    values = {}
    flags = set()
    positionals = []
    i = 1
    while i < len(argv):
        token = argv[i]
        if token in _BOOL_FLAGS:
            flags.add(token)
        elif token.startswith("--"):
            name, eq, value = token.partition("=")
            if name not in _VALUE_FLAGS:
                raise _UsageError(f"unknown argument {token}")
            if not eq:
                if i + 1 >= len(argv):
                    raise _UsageError(f"{name} needs a value")
                i += 1
                value = argv[i]
            values[name] = value
        else:
            positionals.append(token)
        i += 1
    return values, flags, positionals


def _settings(argv):
    values, flags, positionals = _parse(argv)

    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"--format must be json or text, not {fmt}")

    reverify_only = "--reverify-only" in flags
    all_stale = "--all-stale" in flags
    if reverify_only:
        if not positionals and not all_stale:
            raise _UsageError("--reverify-only needs a <component-id> or --all-stale")
        if positionals and all_stale:
            raise _UsageError("--reverify-only takes <component-id>s or --all-stale, not both")
        for flag in ("--retry-feedback", "--max-attempts", "--mode"):
            if flag in values:
                raise _UsageError(f"{flag} does not apply with --reverify-only")
        if "--allow-unisolated-exec" in flags:
            raise _UsageError("--allow-unisolated-exec does not apply with --reverify-only")
    else:
        if all_stale:
            raise _UsageError("--all-stale needs --reverify-only")
        if not positionals:
            raise _UsageError("missing <component-id>")
        if len(positionals) > 1:
            raise _UsageError("more than one <component-id> needs --reverify-only")

    model = values.get("--model")
    if model is None:
        raise _UsageError("missing --model")

    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        raise _UsageError(f"--seed must be an integer, not {values['--seed']}")

    max_attempts = None
    if "--max-attempts" in values:
        try:
            max_attempts = int(values["--max-attempts"])
        except ValueError:
            max_attempts = 0
        if max_attempts < 1:
            raise _UsageError(
                f"--max-attempts must be an integer of at least 1, not {values['--max-attempts']}"
            )

    mode = values.get("--mode")
    if mode is not None and mode not in ("single", "agentic"):
        raise _UsageError(f"--mode must be single or agentic, not {mode}")

    repo_root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()

    toml_path = repo_root / "hotdocs.toml"
    table = {}
    if toml_path.is_file():
        with open(toml_path, "rb") as handle:
            table = tomllib.load(handle).get("generate", {})
    if "max_attempts" in table:
        file_value = table["max_attempts"]
        if not isinstance(file_value, int) or isinstance(file_value, bool) or file_value < 1:
            raise _UsageError(
                f"{toml_path}: [generate] max_attempts must be an integer of at least 1"
            )
        if max_attempts is None:
            max_attempts = file_value
    if "mode" in table:
        if table["mode"] not in ("single", "agentic"):
            raise _UsageError(f"{toml_path}: [generate] mode must be single or agentic")
        if mode is None:
            mode = table["mode"]
    if max_attempts is None:
        max_attempts = 3
    if mode is None:
        mode = "single"

    components_dir = repo_root / "specs" / "components"
    if all_stale:
        ids = sorted(
            _frontmatter(md).get("id") for md in components_dir.glob("*/component.md")
        )
    else:
        ids = positionals
        for component_id in ids:
            if not (
                component_id.startswith("comp-")
                and (components_dir / _slug(component_id) / "component.md").is_file()
            ):
                raise _UsageError(f"unknown component {component_id}")

    retry_feedback = None
    if "--retry-feedback" in values:
        retry_feedback = values["--retry-feedback"].split(",")

    reauthor = None
    if "--reauthor" in values:
        reauthor = values["--reauthor"].split(",")
        if any(not entry for entry in reauthor):
            raise _UsageError("--reauthor needs criterion ids")
        for component_id in ids:
            slug = _slug(component_id)
            if _frontmatter(components_dir / slug / "component.md").get("sealed") is True:
                raise _UsageError(f"--reauthor does not apply to sealed {component_id}")
            for criterion_id in reauthor:
                if not re.fullmatch(r"AC-[A-Za-z0-9-]+", criterion_id) or not _is_generated_test_file(
                    components_dir / slug / "acceptance" / f"{criterion_id}.md"
                ):
                    raise _UsageError(
                        f"{criterion_id} is not a generated-test criterion of {component_id}"
                    )

    return {
        "ids": ids,
        "repo_root": repo_root,
        "model": model,
        "seed": seed,
        "retry_feedback": retry_feedback,
        "max_attempts": max_attempts,
        "mode": mode,
        "allow_unisolated_exec": "--allow-unisolated-exec" in flags,
        "reauthor": reauthor,
        "allow_gaps": "--allow-gaps" in flags,
        "reverify_only": reverify_only,
        "all_stale": all_stale,
        "format": fmt,
    }


def _text_lines(result):
    component_id = _get(result, "component_id")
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
    lines.append(f"license_scan blocked: {json.dumps(_to_json(_get(license_scan, 'blocked')))}")
    lines.append(
        f"secret_scan flagged: {json.dumps(_to_json(_get(_get(result, 'secret_scan'), 'flagged')))}"
    )
    model_call_error = _get(result, "model_call_error")
    if model_call_error is not None:
        lines.append(
            f"model_call_error: {_get(model_call_error, 'category')}: "
            f"{_get(model_call_error, 'message')}"
        )
    if block_reason == "surface_check_failed":
        for finding in _get(_get(result, "surface_report"), "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    report = _get(result, "verification")
    if block_reason in ("test_authoring_failed", "verification_failed", "reverify_failed"):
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
    if license_scan is not None and _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    for path in _get(result, "removed_tests") or []:
        lines.append(f"removed {path}")
    return lines


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        settings = _settings(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(_USAGE, file=sys.stderr)
        return 2

    exit_code = 0
    reverified = blocked_count = current = 0
    for component_id in settings["ids"]:
        try:
            result = run_component_gates(
                component_id, settings["repo_root"],
                model=settings["model"], seed=settings["seed"],
                retry_feedback=settings["retry_feedback"],
                max_attempts=settings["max_attempts"], mode=settings["mode"],
                allow_unisolated_exec=settings["allow_unisolated_exec"],
                reauthor=settings["reauthor"], allow_gaps=settings["allow_gaps"],
                reverify_only=settings["reverify_only"],
            )
        except Exception as exc:
            if type(exc).__name__ != "PreconditionFailure":
                raise
            print(f"generate: {component_id}: {exc}", file=sys.stderr)
            exit_code = 1
            blocked_count += 1
            continue
        hit = _get(result, "provenance_hit") is True
        if _get(result, "blocked") is True:
            blocked_count += 1
            exit_code = 1
        elif hit:
            current += 1
        else:
            reverified += 1
        if settings["all_stale"] and hit:
            continue
        if settings["format"] == "json":
            print(json.dumps(_to_json(result)))
        else:
            print("\n".join(_text_lines(result)))
    if settings["all_stale"]:
        print(
            f"reverify-only: {reverified} reverified, {blocked_count} blocked, {current} current"
        )
    return exit_code
