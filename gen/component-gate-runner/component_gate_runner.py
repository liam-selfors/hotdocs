"""Component gate runner: runs one component through its gauntlet.

Provenance check, generation on a miss, verification, compliance scanning
and provenance write, giving one ``ComponentPipelineResult`` dict.  Also the
``hotdocs generate`` command line (``main``).
"""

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

_REVERIFY_REASONS = (
    "environment differs",
    "dependency code differs",
    "hash formula differs",
    "gates differ",
)

_OUTCOME_REASONS = {
    "generation_failed": "model_call_error",
    "surface_failed": "surface_check_failed",
    "refused": "refused",
}

_LOAD_COUNTER = itertools.count()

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


def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


class _Loader:
    """Loads each dependency afresh, once per run_component_gates call."""

    def __init__(self, repo_root):
        self._repo_root = repo_root
        self._mods = {}

    def __call__(self, slug):
        if slug in self._mods:
            return self._mods[slug]
        module = slug.replace("-", "_")
        directory = Path(self._repo_root) / "gen" / slug
        if not directory.is_dir():
            directory = _tool_root() / "gen" / slug
        path = directory / f"{module}.py"
        name = f"_component_gate_runner_dep_{module}_{next(_LOAD_COUNTER)}"
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        self._mods[slug] = mod
        return mod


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
        "license_scan": None,
        "secret_scan": None,
    }
    result.update(fields)
    return result


def _count_attempt_files(repo_root, component_id):
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    if not directory.is_dir():
        return 0
    return sum(1 for p in directory.iterdir() if p.is_file())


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
):
    load = _Loader(repo_root)
    slug = component_id[len("comp-"):] if component_id.startswith("comp-") else component_id

    sealed = load("provenance-checker").current_sealed_key(component_id, repo_root)
    if sealed is not None:
        return _run_sealed(component_id, repo_root, model, seed, llm_backend, sealed, load)

    checker = load("provenance-checker")
    key = checker.current_provenance_key(component_id, repo_root)
    spec_bundle_hash = _get(key, "spec_bundle_hash")
    gate_versions = _get(key, "gate_versions")
    spec_bundle_parts = _get(key, "spec_bundle_parts")
    check = checker.check_provenance(
        component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts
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

    for criterion_id in reauthor or []:
        test_file = (
            Path(repo_root)
            / "verification"
            / slug
            / "generated-test"
            / f"test_{criterion_id.lower().replace('-', '_')}.py"
        )
        if test_file.exists():
            test_file.unlink()

    if _get(check, "reason") in _REVERIFY_REASONS:
        test_author, judge = load("generation-loop").make_closures(
            model, seed, repo_root, llm_backend
        )
        report = load("verifier-orchestrator").verify(
            component_id, repo_root, judge=judge, test_author=test_author
        )
        license_scan = load("license-scanner").scan(component_id, repo_root)
        secret_scan = load("secret-scanner").scan(repo_root)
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
            for name, value in (manifest.get("generation") or {}).items():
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
            load("provenance-writer").write_provenance(component_id, inputs, repo_root)
            return _result(
                component_id,
                reverified=True,
                verification=report,
                license_scan=license_scan,
                secret_scan=secret_scan,
            )

    bundle = load("spec-bundle-assembler").assemble(component_id, repo_root=repo_root, mode="cold")

    def on_attempt(attempt, generation_result, verification_report):
        try:
            load("provenance-tracker").write_attempt_record(
                component_id, generation_result, verification_report, spec_bundle_hash, repo_root
            )
        except Exception:
            pass

    loop = load("generation-loop").run_attempts(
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
    attempts = _get(loop, "attempts")
    generation_result = _get(loop, "generation_result")
    verification_report = _get(loop, "verification_report")
    surface_report = _get(loop, "surface_report")

    license_scan = load("license-scanner").scan(component_id, repo_root)
    secret_scan = load("secret-scanner").scan(repo_root)

    if _get(generation_result, "files") and verification_report is not None:
        inputs = {
            "component_id": component_id,
            "generation_result": generation_result,
            "verification_report": verification_report,
            "license_scan_result": license_scan,
            "secret_scan_result": secret_scan,
            "provenance_hit": False,
            "attempts": _count_attempt_files(repo_root, component_id),
            "attempt_history": attempts,
            "gate_versions": gate_versions,
            "spec_bundle_parts": spec_bundle_parts,
        }
        load("provenance-writer").write_provenance(component_id, inputs, repo_root)

    blocked = False
    block_reason = None
    model_call_error = None
    if not _get(loop, "passed"):
        blocked = True
        outcome = _get(attempts[-1], "outcome")
        block_reason = _OUTCOME_REASONS.get(outcome)
        if block_reason is None:
            failed = [
                c for c in (_get(verification_report, "criteria") or [])
                if _get(c, "result") == "fail"
            ]
            if failed and all(_get(c, "failure_origin") == "test" for c in failed):
                block_reason = "test_authoring_failed"
            else:
                block_reason = "verification_failed"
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


def _run_sealed(component_id, repo_root, model, seed, llm_backend, sealed, load):
    test_author, judge = load("generation-loop").make_closures(model, seed, repo_root, llm_backend)
    report = load("verifier-orchestrator").verify(
        component_id, repo_root, judge=judge, test_author=test_author
    )
    license_scan = load("license-scanner").scan(component_id, repo_root)
    secret_scan = load("secret-scanner").scan(repo_root)
    inputs = {
        "component_id": component_id,
        "owners": _get(sealed, "owners"),
        "source_path": _get(sealed, "source_path"),
        "source_hash": _get(sealed, "source_hash"),
        "verifier_version": _get(sealed, "verifier_version"),
        "verification_report": report,
    }
    load("provenance-writer").write_sealed_provenance(component_id, inputs, repo_root)
    failed = _get(report, "overall") == "fail"
    return _result(
        component_id,
        blocked=failed,
        block_reason="verification_failed" if failed else None,
        verification=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
    )


def to_json(value):
    """Convert a value into one json.dumps accepts (json-values.md)."""
    try:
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
            return sorted(items, key=lambda i: json.dumps(i, sort_keys=True))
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
    except Exception:
        return repr(value)


class _UsageError(Exception):
    pass


def _is_sealed(component_md):
    lines = component_md.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            return False
        name, _, val = line.partition(":")
        if name.strip() == "sealed" and val.strip() == "true":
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
        raise _UsageError("expected first word 'generate'")
    values = {}
    positionals = []
    allow_unisolated_exec = False
    i = 1
    while i < len(argv):
        token = argv[i]
        if token == "--allow-unisolated-exec":
            allow_unisolated_exec = True
        elif token.startswith("--"):
            name, eq, value = token.partition("=")
            if name not in _VALUE_FLAGS:
                raise _UsageError(f"unknown argument: {token}")
            if not eq:
                if i + 1 >= len(argv):
                    raise _UsageError(f"{name} needs a value")
                i += 1
                value = argv[i]
            values[name] = value
        else:
            positionals.append(token)
        i += 1
    if len(positionals) > 1:
        raise _UsageError(f"unknown argument: {positionals[1]}")
    if not positionals:
        raise _UsageError("missing <component-id>")
    component_id = positionals[0]
    if "--model" not in values:
        raise _UsageError("missing --model")
    repo_root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()
    slug = component_id[len("comp-"):]
    component_md = repo_root / "specs" / "components" / slug / "component.md"
    if not component_id.startswith("comp-") or not component_md.is_file():
        raise _UsageError(f"unknown component: {component_id}")
    try:
        seed = int(values.get("--seed", "0"))
    except ValueError:
        raise _UsageError(f"--seed must be an integer: {values['--seed']}")
    max_attempts = 3
    if "--max-attempts" in values:
        try:
            max_attempts = int(values["--max-attempts"])
        except ValueError:
            max_attempts = 0
        if max_attempts < 1:
            raise _UsageError(
                f"--max-attempts must be an integer of at least 1: {values['--max-attempts']}"
            )
    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"--format must be json or text: {fmt}")
    if "--mode" in values and values["--mode"] not in ("single", "agentic"):
        raise _UsageError(f"--mode must be single or agentic: {values['--mode']}")
    mode = values.get("--mode", "single")

    toml_path = repo_root / "hotdocs.toml"
    if toml_path.is_file():
        with open(toml_path, "rb") as fh:
            table = tomllib.load(fh).get("generate", {})
        if "max_attempts" in table:
            file_max = table["max_attempts"]
            if not isinstance(file_max, int) or isinstance(file_max, bool) or file_max < 1:
                raise _UsageError(
                    f"{toml_path}: [generate] max_attempts must be an integer of at least 1"
                )
            if "--max-attempts" not in values:
                max_attempts = file_max
        if "mode" in table:
            if table["mode"] not in ("single", "agentic"):
                raise _UsageError(f"{toml_path}: [generate] mode must be single or agentic")
            if "--mode" not in values:
                mode = table["mode"]

    retry_feedback = (
        values["--retry-feedback"].split(",") if "--retry-feedback" in values else None
    )

    reauthor = None
    if "--reauthor" in values:
        reauthor = values["--reauthor"].split(",")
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
        "model": values["--model"],
        "seed": seed,
        "retry_feedback": retry_feedback,
        "max_attempts": max_attempts,
        "mode": mode,
        "allow_unisolated_exec": allow_unisolated_exec,
        "reauthor": reauthor,
        "format": fmt,
    }


def _text_lines(result):
    lines = []
    if result["provenance_hit"]:
        status = "provenance hit"
    elif result["reverified"]:
        status = "reverified"
    else:
        status = result["block_reason"] if result["blocked"] else "passed"
    lines.append(f"{result['component_id']}: {status}")
    for attempt in result["attempts"] or []:
        lines.append(f"attempt {_get(attempt, 'number')}: {_get(attempt, 'outcome')}")
    license_scan = result["license_scan"]
    secret_scan = result["secret_scan"]
    lines.append(f"license_scan blocked: {json.dumps(to_json(_get(license_scan, 'blocked')))}")
    lines.append(f"secret_scan flagged: {json.dumps(to_json(_get(secret_scan, 'flagged')))}")
    error = result["model_call_error"]
    if error is not None:
        lines.append(f"model_call_error: {_get(error, 'category')}: {_get(error, 'message')}")
    if result["block_reason"] == "surface_check_failed":
        for finding in _get(result["surface_report"], "findings") or []:
            lines.append(f"surface: {_get(finding, 'message')}")
    verification = result["verification"]
    if result["block_reason"] == "test_authoring_failed":
        for criterion in _get(verification, "criteria") or []:
            if _get(criterion, "result") == "fail":
                detail = _get(criterion, "failure_detail")
                lines.append(f"{_get(criterion, 'id')}: {_get(detail, 'message')}")
    mutation_error = _get(verification, "mutation_error")
    if mutation_error is not None:
        message = mutation_error if isinstance(mutation_error, str) else _get(mutation_error, "message")
        lines.append(f"mutation_error: {message}")
    if _get(license_scan, "evaluated") is False:
        lines.append(f"license_scan not evaluated: {_get(license_scan, 'reason')}")
    return lines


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
        args["component_id"],
        args["repo_root"],
        args["model"],
        args["seed"],
        None,
        args["retry_feedback"],
        max_attempts=args["max_attempts"],
        mode=args["mode"],
        allow_unisolated_exec=args["allow_unisolated_exec"],
        reauthor=args["reauthor"],
    )
    if args["format"] == "json":
        print(json.dumps(to_json(result)))
    else:
        for line in _text_lines(result):
            print(line)
    if result["block_reason"] in ("model_call_error", "test_authoring_failed"):
        return 1
    return 0
