"""Provenance tracker: `hotdocs verify` readiness checks and attempt records."""
from __future__ import annotations

import dataclasses
import enum
import importlib.util
import json
import math
import re
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path, PurePath

import yaml

_DASH = "\u2014"

_USAGE_VERIFY = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] [--seed=<n>] "
    "[--rerun=<P-id>...] [--rerun-on-env-drift] [--repo-root=<dir>] [--format=json|text]"
)
_USAGE_TRACK = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"


# ---------------------------------------------------------------------------
# JSON conversion (specs/architecture/json-values.md)
# ---------------------------------------------------------------------------

def to_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (key if isinstance(key, str) else str(key)): to_json(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [to_json(item) for item in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(item) for item in value]
        return sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return to_json(value.value)
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return to_json(to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: to_json(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            key: to_json(item)
            for key, item in vars(value).items()
            if not key.startswith("_") and not callable(item)
        }
    return repr(value)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get(obj, name):
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next((parent.parent for parent in here.parents if parent.name == "gen"), here.parent)


def _load(slug: str, module_name: str, repo_root) -> object:
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module_name}.py"
    locations = None
    if not path.is_file():
        path = directory / module_name / "__init__.py"
        locations = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module_name, path, submodule_search_locations=locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)


def _frontmatter(path: Path) -> dict:
    match = _FRONTMATTER.match(path.read_text(encoding="utf-8"))
    if match is None:
        return {}
    return yaml.safe_load(match.group(1)) or {}


def _corpus(repo_root) -> list:
    """(component id, realizes list) for every specs/components/*/component.md."""
    out = []
    for path in sorted((Path(repo_root) / "specs" / "components").glob("*/component.md")):
        data = _frontmatter(path)
        out.append((data.get("id"), data.get("realizes") or []))
    return out


def _changes(result) -> str:
    changes = list(_get(result, "environment_changes") or [])
    if not changes:
        return "no details"
    if len(changes) > 5:
        return "; ".join(changes[:5]) + f"; and {len(changes) - 5} more"
    return "; ".join(changes)


def _failed_rids(report) -> list:
    results = _get(report, "requirement_results") or {}
    return sorted(rid for rid, outcome in results.items() if outcome == "fail")


def _miss_reason(cid: str, result) -> str:
    reason = _get(result, "reason")
    if reason == "environment differs":
        return (
            f"{cid}: environment differs ({_changes(result)}) {_DASH} "
            f"hotdocs generate {cid} re-verifies the committed code"
        )
    if reason == "environment unavailable":
        error = _get(result, "environment_error")
        if error is None:
            error = "unknown error"
        return (
            f"{cid}: environment unavailable ({error}) {_DASH} the record was not "
            f"compared; run hotdocs verify again once the environment works"
        )
    if reason is None:
        reason = "unknown reason"
    return f"{cid}: no provenance for current spec state ({reason}) {_DASH} run hotdocs generate {cid}"


def _scenario_entry(report, capability_id):
    entry = _get(report, capability_id)
    return _get(entry, "overall"), list(_get(entry, "scenarios") or [])


def _failed_scenarios(scenarios) -> str:
    return ", ".join(
        str(_get(scenario, "id")) for scenario in scenarios if _get(scenario, "result") == "fail"
    )


def _no_scenarios(capability_id: str) -> str:
    return (
        f"{capability_id}: has no capability scenarios; add a CS- scenario to its "
        f"file under specs/product/"
    )


def _capability_reason(capability_id: str, result):
    overall, scenarios = _scenario_entry(_get(result, "capability_scenario_report"), capability_id)
    if overall == "pass":
        return None
    if not scenarios:
        return _no_scenarios(capability_id)
    return f"{capability_id}: capability scenarios failed: {_failed_scenarios(scenarios)}"


# ---------------------------------------------------------------------------
# check_readiness
# ---------------------------------------------------------------------------

def check_readiness(
    repo_root: Path,
    changed_ids: list[str] | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
    *,
    rerun_on_env_drift: bool = False,
    rerun: list[str] | None = None,
):
    modules: dict = {}

    def dep(slug: str, module_name: str):
        if module_name not in modules:
            modules[module_name] = _load(slug, module_name, repo_root)
        return modules[module_name]

    corpus = _corpus(repo_root)
    if changed_ids:
        scope = "blast-radius"
        impact = dep("impact-analyzer", "impact_analyzer")
        blast = impact.compute_blast_radius(list(changed_ids), repo_root)
        precondition_error = _get(blast, "precondition_error")
        if precondition_error is not None:
            return {
                "scope": scope,
                "ready": False,
                "components": {},
                "capabilities": {},
                "secret_scan": None,
                "not_ready_reasons": [f"blast radius unavailable: {precondition_error}"],
            }
        component_ids = [_get(entry, "component_id") for entry in _get(blast, "impacted") or []]
    else:
        scope = "whole-corpus"
        component_ids = [cid for cid, _ in corpus if cid]

    components: dict = {}
    capabilities: dict = {}
    reasons: list = []

    for cid in component_ids:
        checker = dep("provenance-checker", "provenance_checker")
        if checker.current_sealed_key(cid, repo_root) is not None:
            sealed = checker.check_sealed_provenance(cid, repo_root)
            components[cid] = sealed
            if not _get(sealed, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(sealed, 'reason')} {_DASH} run hotdocs generate {cid}"
                )
            continue
        try:
            key = checker.current_provenance_key(cid, repo_root)
        except Exception as exc:
            components[cid] = {"hit": False, "reason": f"spec bundle unavailable: {exc}"}
            reasons.append(f"{cid}: spec bundle unavailable: {exc}")
            continue
        result = checker.check_provenance(
            cid, _get(key, "spec_bundle_hash"), _get(key, "gate_versions"), repo_root
        )
        if not _get(result, "hit"):
            if rerun_on_env_drift and _get(result, "reason") == "environment differs":
                report = dep("verifier-orchestrator", "verifier_orchestrator").verify(cid, repo_root)
                scan = dep("license-scanner", "license_scanner").scan(cid, repo_root)
                entry = to_json(result)
                entry["rerun"] = {"verification_report": report, "license_scan": scan}
                components[cid] = entry
                if _get(report, "overall") != "pass":
                    what = "verification"
                    failed = _failed_rids(report)
                    if failed:
                        what += f" ({', '.join(failed)})"
                elif _get(scan, "blocked") is True:
                    what = "license_scan"
                else:
                    continue
                reasons.append(
                    f"{cid}: environment differs ({_changes(result)}) {_DASH} "
                    f"failed when run again here: {what}"
                )
                continue
            components[cid] = result
            reasons.append(_miss_reason(cid, result))
            continue
        components[cid] = result
        parts = []
        report = _get(result, "verification_report")
        if _get(report, "overall") != "pass":
            failed = _failed_rids(report)
            parts.append("verification failed" + (f" ({', '.join(failed)})" if failed else ""))
        if _get(_get(result, "license_scan"), "blocked") is True:
            parts.append("license_scan blocked")
        if parts:
            reasons.append(f"{cid}: " + "; ".join(parts))

    scope_set = set(component_ids)
    rerun_set = set(rerun or [])
    intersecting = {cap for cid, realizes in corpus if cid in scope_set for cap in realizes}
    for cap in sorted(intersecting | rerun_set):
        verifier = dep("capability-scenario-verifier", "capability_scenario_verifier")
        if cap in rerun_set:
            result = verifier.run_capability_gates(
                cap, repo_root, model, seed, llm_backend, rerun=True
            )
        else:
            checked = verifier.check_capability_provenance(cap, repo_root)
            env_differs = _get(checked, "reason") == "environment differs"
            if _get(checked, "hit"):
                result = checked
            elif env_differs and rerun_on_env_drift:
                report = verifier.rerun_capability_scenarios(cap, repo_root)
                entry = to_json(checked)
                entry["rerun"] = {"capability_scenario_report": report}
                capabilities[cap] = entry
                overall, scenarios = _scenario_entry(report, cap)
                if overall == "pass":
                    continue
                if not scenarios:
                    reasons.append(_no_scenarios(cap))
                else:
                    reasons.append(
                        f"{cap}: environment differs ({_changes(checked)}) {_DASH} "
                        f"scenarios failed when run again here: {_failed_scenarios(scenarios)}"
                    )
                continue
            elif model is None:
                capabilities[cap] = checked
                if env_differs:
                    reasons.append(
                        f"{cap}: environment differs ({_changes(checked)}) {_DASH} pass --model "
                        f"for a fresh run, or --rerun-on-env-drift to run its committed tests here"
                    )
                else:
                    reasons.append(f"{cap}: needs a fresh run; pass --model")
                continue
            else:
                result = verifier.run_capability_gates(cap, repo_root, model, seed, llm_backend)
        capabilities[cap] = result
        reason = _capability_reason(cap, result)
        if reason is not None:
            reasons.append(reason)

    secret_scan = None
    if component_ids:
        try:
            scanner = dep("secret-scanner", "secret_scanner")
            scanned = scanner.scan(repo_root)
        except Exception as exc:
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            to_dict = getattr(scanned, "to_dict", None)
            secret_scan = to_dict() if callable(to_dict) else scanned
            if _get(scanned, "flagged"):
                reasons.append(
                    "secret_scan flagged: "
                    + ", ".join(
                        f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                        for m in _get(scanned, "matches") or []
                    )
                )

    return {
        "scope": scope,
        "ready": not reasons,
        "components": components,
        "capabilities": capabilities,
        "secret_scan": secret_scan,
        "not_ready_reasons": reasons,
    }


# ---------------------------------------------------------------------------
# Attempt records
# ---------------------------------------------------------------------------

def _attempts_dir(component_id: str, repo_root) -> Path:
    return Path(repo_root) / ".hotdocs" / "attempts" / component_id


def write_attempt_record(
    component_id: str,
    generation_result,
    verification_report,
    spec_bundle_hash: str,
    repo_root: Path,
) -> dict:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    directory = _attempts_dir(component_id, repo_root)
    directory.mkdir(parents=True, exist_ok=True)
    attempt_id = f"{timestamp}-{len(list(directory.glob('*.json'))):06x}"
    record = {
        "attempt_id": attempt_id,
        "component_id": component_id,
        "timestamp": timestamp,
        "spec_bundle_hash": spec_bundle_hash,
        "generation": to_json(generation_result),
        "verification": to_json(verification_report),
    }
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2))
    return record


def last_requirement_failures(component_id: str, repo_root: Path) -> list[str]:
    for path in sorted(_attempts_dir(component_id, repo_root).glob("*.json"), reverse=True):
        verification = json.loads(path.read_text(encoding="utf-8")).get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        failures = []
        for rid, outcome in (verification.get("requirement_results") or {}).items():
            if outcome != "fail":
                continue
            not_passing = [
                c for c in criteria if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if not_passing and all(
                c.get("failure_origin") in ("test", "environment") for c in not_passing
            ):
                continue
            failures.append(rid)
        return sorted(failures)
    return []


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

class _UsageError(Exception):
    pass


def _parse(args, value_flags, bool_flags):
    values: dict = {}
    bools: set = set()
    positionals: list = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
            if name not in value_flags:
                raise _UsageError(f"unknown argument: {arg}")
        elif arg in value_flags:
            name = arg
            if i + 1 >= len(args) or args[i + 1].startswith("--"):
                raise _UsageError(f"{arg} needs a value")
            i += 1
            value = args[i]
        elif arg in bool_flags:
            bools.add(arg)
            i += 1
            continue
        elif arg.startswith("-"):
            raise _UsageError(f"unknown argument: {arg}")
        else:
            positionals.append(arg)
            i += 1
            continue
        values.setdefault(name, []).append(value)
        i += 1
    return values, bools, positionals


def _repo_root(values) -> Path:
    return Path(values["--repo-root"][-1]) if "--repo-root" in values else Path.cwd()


def _verify(args) -> int:
    values, bools, positionals = _parse(
        args,
        {"--changed", "--model", "--seed", "--rerun", "--repo-root", "--format"},
        {"--rerun-on-env-drift"},
    )
    if positionals:
        raise _UsageError(f"unknown argument: {positionals[0]}")
    model = values["--model"][-1] if "--model" in values else None
    if model is not None and (not model.strip() or model.startswith("-")):
        raise _UsageError(f"--model needs a model id, not {model!r}")
    seed = 0
    if "--seed" in values:
        try:
            seed = int(values["--seed"][-1])
        except ValueError:
            raise _UsageError(f"--seed must be an integer, not {values['--seed'][-1]!r}")
    fmt = values["--format"][-1] if "--format" in values else "text"
    if fmt not in ("json", "text"):
        raise _UsageError(f"--format must be json or text, not {fmt!r}")
    repo_root = _repo_root(values)
    rerun = values.get("--rerun")
    if rerun:
        if model is None:
            raise _UsageError("--rerun needs --model")
        realized = {cap for _, realizes in _corpus(repo_root) for cap in realizes}
        for capability_id in rerun:
            if capability_id not in realized:
                raise _UsageError(f"no component realizes {capability_id}")
    kwargs = {"rerun_on_env_drift": "--rerun-on-env-drift" in bools}
    if rerun:
        kwargs["rerun"] = rerun
    report = check_readiness(repo_root, values.get("--changed"), model, seed, **kwargs)
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _track_feedback(args) -> int:
    values, _, positionals = _parse(args, {"--repo-root"}, set())
    if not positionals:
        raise _UsageError("missing <component-id>")
    if len(positionals) > 1:
        raise _UsageError(f"unknown argument: {positionals[1]}")
    failures = last_requirement_failures(positionals[0], _repo_root(values))
    if failures:
        print(",".join(failures))
    return 0


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:1] == ["verify"]:
        usage, handler, rest = _USAGE_VERIFY, _verify, argv[1:]
    elif argv[:2] == ["track", "feedback"]:
        usage, handler, rest = _USAGE_TRACK, _track_feedback, argv[2:]
    else:
        print(f"usage error: unknown command: {' '.join(argv[:2])!r}", file=sys.stderr)
        print(_USAGE_VERIFY + "\n" + _USAGE_TRACK, file=sys.stderr)
        return 2
    try:
        return handler(rest)
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(usage, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
