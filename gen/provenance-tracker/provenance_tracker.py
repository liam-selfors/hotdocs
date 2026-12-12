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

USAGE_VERIFY = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text]"
)
USAGE_FEEDBACK = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"
USAGE_ANY = USAGE_VERIFY + " | " + USAGE_FEEDBACK.replace("usage: ", "")

_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def to_json(value):
    """Convert any value to plain JSON values (specs/architecture/json-values.md)."""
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
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return to_json(value.value)
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return to_json(to_dict())
    if dataclasses.is_dataclass(value):
        return {
            f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            k: to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load(slug: str, module_name: str, repo_root):
    """Load a dependency module afresh from repo_root, else the tool root."""
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module_name}.py"
    locations = None
    if not path.is_file():
        path = base / module_name / "__init__.py"
        locations = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module_name, path, submodule_search_locations=locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _frontmatters(root: Path) -> list:
    result = []
    for path in sorted(root.glob("specs/components/*/component.md")):
        match = _FRONTMATTER.match(path.read_text(encoding="utf-8"))
        data = yaml.safe_load(match.group(1)) if match else None
        result.append(data if isinstance(data, dict) else {})
    return result


# ---------------------------------------------------------------------------
# Attempt records
# ---------------------------------------------------------------------------


def write_attempt_record(
    component_id: str,
    generation_result,
    verification_report,
    spec_bundle_hash: str,
    repo_root: Path,
) -> dict:
    now = datetime.now(timezone.utc)
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    attempt_id = f"{timestamp}-{now.microsecond:06x}"
    record = {
        "attempt_id": attempt_id,
        "component_id": component_id,
        "timestamp": timestamp,
        "spec_bundle_hash": spec_bundle_hash,
        "generation": to_json(generation_result),
        "verification": to_json(verification_report),
    }
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2))
    return record


def last_requirement_failures(component_id: str, repo_root: Path) -> list[str]:
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        record = json.loads(path.read_text(encoding="utf-8"))
        verification = record.get("verification")
        if verification is None:
            continue
        results = verification.get("requirement_results") or {}
        criteria = verification.get("criteria") or []
        failures = []
        for rid, outcome in results.items():
            if outcome != "fail":
                continue
            origins = [
                c.get("failure_origin", "implementation")
                for c in criteria
                if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if origins and all(o in ("test", "environment") for o in origins):
                continue
            failures.append(rid)
        return sorted(failures)
    return []


# ---------------------------------------------------------------------------
# Readiness
# ---------------------------------------------------------------------------


def _miss_reason(cid: str, result) -> str:
    reason = _get(result, "reason")
    if reason == "environment differs":
        changes = list(_get(result, "environment_changes") or [])
        if not changes:
            text = "no details"
        elif len(changes) > 5:
            text = "; ".join(changes[:5]) + f"; and {len(changes) - 5} more"
        else:
            text = "; ".join(changes)
        return (
            f"{cid}: environment differs ({text}) — "
            f"hotdocs generate {cid} re-verifies the committed code"
        )
    shown = "unknown reason" if reason is None else reason
    return f"{cid}: no provenance for current spec state ({shown}) — run hotdocs generate {cid}"


def _check_component(pc, cid, repo_root, components, reasons):
    sealed_key = pc.current_sealed_key(cid, repo_root)
    if sealed_key is not None:
        result = pc.check_sealed_provenance(cid, repo_root)
        components[cid] = result
        if not _get(result, "hit"):
            reasons.append(
                f"{cid}: sealed provenance {_get(result, 'reason')} — run hotdocs generate {cid}"
            )
        return
    try:
        key = pc.current_provenance_key(cid, repo_root)
    except Exception as exc:
        components[cid] = {"hit": False, "reason": f"spec bundle unavailable: {exc}"}
        reasons.append(f"{cid}: spec bundle unavailable: {exc}")
        return
    result = pc.check_provenance(
        cid, _get(key, "spec_bundle_hash"), _get(key, "gate_versions"), repo_root
    )
    components[cid] = result
    if not _get(result, "hit"):
        reasons.append(_miss_reason(cid, result))
        return
    report = _get(result, "verification_report")
    if _get(report, "overall") != "pass":
        results = _get(report, "requirement_results") or {}
        failed = [rid for rid, outcome in results.items() if outcome == "fail"]
        reasons.append(f"{cid}: verification failed: {', '.join(failed)}")
    if _get(_get(result, "license_scan"), "blocked") is True:
        reasons.append(f"{cid}: license_scan blocked")


def _check_capability(csv, cap, repo_root, model, seed, llm_backend, capabilities, reasons):
    result = csv.check_capability_provenance(cap, repo_root)
    if not _get(result, "hit"):
        if model is None:
            capabilities[cap] = result
            reasons.append(f"{cap}: needs a fresh run; pass --model")
            return
        result = csv.run_capability_gates(cap, repo_root, model, seed, llm_backend)
    capabilities[cap] = result
    entry = _get(_get(result, "capability_scenario_report"), cap)
    if _get(entry, "overall") == "pass":
        return
    scenarios = _get(entry, "scenarios") or []
    if not scenarios:
        reasons.append(
            f"{cap}: has no capability scenarios; add a CS- scenario to its file under specs/product/"
        )
        return
    failed = [_get(s, "id") for s in scenarios if _get(s, "result") == "fail"]
    reasons.append(f"{cap}: capability scenarios failed: {', '.join(failed)}")


def check_readiness(
    repo_root: Path,
    changed_ids: list[str] | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
) -> dict:
    root = Path(repo_root)
    scope = "blast-radius" if changed_ids else "whole-corpus"
    components: dict = {}
    capabilities: dict = {}
    reasons: list = []
    secret_scan = None
    frontmatters = _frontmatters(root)

    if changed_ids:
        ia = _load("impact-analyzer", "impact_analyzer", repo_root)
        blast = ia.compute_blast_radius(list(changed_ids), repo_root)
        error = _get(blast, "precondition_error")
        if error is not None:
            return {
                "scope": scope,
                "ready": False,
                "components": components,
                "capabilities": capabilities,
                "secret_scan": None,
                "not_ready_reasons": [f"blast radius unavailable: {error}"],
            }
        component_ids = [_get(e, "component_id") for e in _get(blast, "impacted") or []]
    else:
        component_ids = [fm["id"] for fm in frontmatters if fm.get("id")]

    if component_ids:
        pc = _load("provenance-checker", "provenance_checker", repo_root)
        for cid in component_ids:
            _check_component(pc, cid, repo_root, components, reasons)

    in_scope = set(component_ids)
    caps = set()
    for fm in frontmatters:
        if fm.get("id") in in_scope:
            realizes = fm.get("realizes") or []
            caps.update([realizes] if isinstance(realizes, str) else realizes)

    if caps:
        csv = _load("capability-scenario-verifier", "capability_scenario_verifier", repo_root)
        for cap in sorted(caps):
            _check_capability(csv, cap, repo_root, model, seed, llm_backend, capabilities, reasons)

    if component_ids:
        try:
            scanner = _load("secret-scanner", "secret_scanner", repo_root)
            result = scanner.scan(repo_root)
        except Exception as exc:
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            to_dict = getattr(result, "to_dict", None)
            secret_scan = to_dict() if callable(to_dict) else result
            if _get(result, "flagged"):
                matches = _get(result, "matches") or []
                reasons.append(
                    "secret_scan flagged: "
                    + ", ".join(
                        f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                        for m in matches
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
# CLI
# ---------------------------------------------------------------------------


class _UsageError(Exception):
    def __init__(self, cause: str, usage: str):
        super().__init__(cause)
        self.usage = usage


def _parse(tokens, flags, usage):
    values: dict = {}
    positionals: list = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        name, eq, value = token.partition("=")
        if name in flags:
            if not eq:
                if i + 1 >= len(tokens):
                    raise _UsageError(f"{name} needs a value", usage)
                i += 1
                value = tokens[i]
            values.setdefault(name, []).append(value)
        elif token.startswith("-"):
            raise _UsageError(f"unknown argument: {token}", usage)
        else:
            positionals.append(token)
        i += 1
    return values, positionals


def _verify(tokens) -> int:
    values, positionals = _parse(
        tokens, {"--changed", "--model", "--seed", "--repo-root", "--format"}, USAGE_VERIFY
    )
    if positionals:
        raise _UsageError(f"unknown argument: {positionals[0]}", USAGE_VERIFY)
    seed_text = values.get("--seed", ["0"])[-1]
    try:
        seed = int(seed_text)
    except ValueError:
        raise _UsageError(f"--seed must be an integer: {seed_text}", USAGE_VERIFY)
    fmt = values.get("--format", ["text"])[-1]
    if fmt not in ("json", "text"):
        raise _UsageError(f"invalid --format: {fmt}", USAGE_VERIFY)
    report = check_readiness(
        Path(values.get("--repo-root", ["."])[-1]),
        changed_ids=values.get("--changed"),
        model=values.get("--model", [None])[-1],
        seed=seed,
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _feedback(tokens) -> int:
    values, positionals = _parse(tokens, {"--repo-root"}, USAGE_FEEDBACK)
    if not positionals:
        raise _UsageError("missing <component-id>", USAGE_FEEDBACK)
    if len(positionals) > 1:
        raise _UsageError(f"unknown argument: {positionals[1]}", USAGE_FEEDBACK)
    failures = last_requirement_failures(
        positionals[0], Path(values.get("--repo-root", ["."])[-1])
    )
    if failures:
        print(",".join(failures))
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        if argv[:1] == ["verify"]:
            return _verify(argv[1:])
        if argv[:2] == ["track", "feedback"]:
            return _feedback(argv[2:])
        raise _UsageError(f"unknown command: {' '.join(argv[:2])}", USAGE_ANY)
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(exc.usage, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
