"""Provenance Tracker: `hotdocs verify` readiness checks and attempt records."""

from __future__ import annotations

import dataclasses
import enum
import importlib.util
import json
import math
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path, PurePath

import yaml

VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text]"
)
FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"


class _Record(dict):
    """A plain dict whose keys are also readable as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


# ---------------------------------------------------------------------------
# Helpers


def _get(obj, key, default=None):
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def to_json(value):
    """Convert a value to plain JSON values (specs/architecture/json-values.md)."""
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


def _tool_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent


def _load_dep(slug, module_name, repo_root):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module_name}.py"
    search = None
    if not path.is_file():
        path = base / module_name / "__init__.py"
        search = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module_name, path, submodule_search_locations=search
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _frontmatter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    end = lines.index("---", 1)
    return yaml.safe_load("\n".join(lines[1:end])) or {}


# ---------------------------------------------------------------------------
# check_readiness


def check_readiness(
    repo_root: Path,
    changed_ids: list[str] | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
):
    root = Path(repo_root)
    reasons: list[str] = []
    components: dict = {}
    capabilities: dict = {}
    secret_scan = None

    entries = []
    for path in sorted(root.glob("specs/components/*/component.md")):
        fm = _frontmatter(path)
        entries.append((fm.get("id"), fm.get("realizes") or []))

    if changed_ids:
        scope = "blast-radius"
        ia = _load_dep("impact-analyzer", "impact_analyzer", root)
        report = ia.compute_blast_radius(list(changed_ids), repo_root)
        precondition_error = _get(report, "precondition_error")
        if precondition_error is not None:
            return _Record(
                scope=scope,
                ready=False,
                components={},
                capabilities={},
                secret_scan=None,
                not_ready_reasons=[
                    f"blast radius unavailable: {precondition_error}"
                ],
            )
        ids = [_get(entry, "component_id") for entry in _get(report, "impacted")]
    else:
        scope = "whole-corpus"
        ids = [cid for cid, _ in entries]

    pc = _load_dep("provenance-checker", "provenance_checker", root)

    for cid in ids:
        sealed_key = pc.current_sealed_key(cid, repo_root)
        if sealed_key is None:
            key = pc.current_provenance_key(cid, repo_root)
            result = pc.check_provenance(
                cid,
                _get(key, "spec_bundle_hash"),
                _get(key, "gate_versions"),
                repo_root,
            )
            components[cid] = result
            if not _get(result, "hit"):
                reasons.append(
                    f"{cid}: no provenance for current spec state — "
                    f"run hotdocs generate {cid}"
                )
                continue
            vr = _get(result, "verification_report")
            if _get(vr, "overall") != "pass":
                fails = [
                    rid
                    for rid, outcome in (_get(vr, "requirement_results") or {}).items()
                    if outcome == "fail"
                ]
                reason = f"{cid}: verification failed"
                if fails:
                    reason += ": " + ", ".join(fails)
                reasons.append(reason)
            if _get(_get(result, "license_scan"), "blocked") is True:
                reasons.append(f"{cid}: license_scan blocked")
        else:
            result = pc.check_sealed_provenance(cid, repo_root)
            components[cid] = result
            if not _get(result, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(result, 'reason')} — "
                    f"run hotdocs generate {cid}"
                )

    scope_set = set(ids)
    caps = sorted(
        {cap for cid, realizes in entries if cid in scope_set for cap in realizes}
    )
    if caps:
        csv = _load_dep(
            "capability-scenario-verifier", "capability_scenario_verifier", root
        )
        for cap in caps:
            result = csv.check_capability_provenance(cap, repo_root)
            if not _get(result, "hit"):
                if model is None:
                    capabilities[cap] = result
                    reasons.append(f"{cap}: needs a fresh run; pass --model")
                    continue
                result = csv.run_capability_gates(
                    cap, repo_root, model, seed, llm_backend
                )
            capabilities[cap] = result
            cap_report = _get(_get(result, "capability_scenario_report"), cap)
            if _get(cap_report, "overall") != "pass":
                scenarios = _get(cap_report, "scenarios")
                if not scenarios:
                    reasons.append(
                        f"{cap}: has no capability scenarios; add a CS- scenario "
                        f"to its file under specs/product/"
                    )
                else:
                    failed = [
                        _get(s, "id") for s in scenarios if _get(s, "result") == "fail"
                    ]
                    reasons.append(
                        f"{cap}: capability scenarios failed: {', '.join(failed)}"
                    )

    if ids:
        try:
            ss = _load_dep("secret-scanner", "secret_scanner", root)
            scan_result = ss.scan(repo_root)
        except Exception as exc:  # reported, never raised (R-TRACK-016)
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            to_dict = getattr(scan_result, "to_dict", None)
            secret_scan = to_dict() if callable(to_dict) else scan_result
            if _get(scan_result, "flagged"):
                reasons.append(
                    "secret_scan flagged: "
                    + ", ".join(
                        f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                        for m in _get(scan_result, "matches")
                    )
                )

    return _Record(
        scope=scope,
        ready=not reasons,
        components=components,
        capabilities=capabilities,
        secret_scan=secret_scan,
        not_ready_reasons=reasons,
    )


# ---------------------------------------------------------------------------
# Attempt records


def write_attempt_record(
    component_id: str,
    generation_result,
    verification_report,
    spec_bundle_hash: str,
    repo_root: Path,
):
    now = datetime.now(timezone.utc)
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    attempt_id = f"{timestamp}-{now.microsecond:06d}"
    record = _Record(
        attempt_id=attempt_id,
        component_id=component_id,
        timestamp=timestamp,
        spec_bundle_hash=spec_bundle_hash,
        generation=to_json(generation_result),
        verification=to_json(verification_report),
    )
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as fh:
        fh.write(json.dumps(record, indent=2))
    return record


def _no_feedback(rid, criteria):
    origins = [
        c.get("failure_origin", "implementation")
        for c in criteria
        if c.get("covers") == rid and c.get("result") != "pass"
    ]
    return bool(origins) and all(o in ("test", "environment") for o in origins)


def last_requirement_failures(component_id: str, repo_root: Path) -> list[str]:
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        record = json.loads(path.read_text(encoding="utf-8"))
        verification = record.get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        return [
            rid
            for rid, outcome in verification.get("requirement_results", {}).items()
            if outcome == "fail" and not _no_feedback(rid, criteria)
        ]
    return []


# ---------------------------------------------------------------------------
# CLI


class _UsageError(Exception):
    pass


def _parse(tokens, flags):
    values: dict = {}
    positional: list = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        name, eq, val = tok.partition("=")
        if name in flags:
            if not eq:
                i += 1
                if i >= len(tokens):
                    raise _UsageError(f"{name} requires a value")
                val = tokens[i]
            values.setdefault(name, []).append(val)
        elif tok.startswith("-"):
            raise _UsageError(f"unknown argument: {tok}")
        else:
            positional.append(tok)
        i += 1
    return values, positional


def _usage_error(cause, usage):
    print(f"usage error: {cause}", file=sys.stderr)
    print(usage, file=sys.stderr)
    return 2


def _verify(tokens):
    try:
        values, positional = _parse(
            tokens, {"--changed", "--model", "--seed", "--repo-root", "--format"}
        )
        if positional:
            raise _UsageError(f"unknown argument: {positional[0]}")
        seed_text = values.get("--seed", ["0"])[-1]
        try:
            seed = int(seed_text)
        except ValueError:
            raise _UsageError(f"--seed must be an integer: {seed_text}") from None
        fmt = values.get("--format", ["text"])[-1]
        if fmt not in ("json", "text"):
            raise _UsageError(f"invalid --format: {fmt}")
    except _UsageError as exc:
        return _usage_error(exc, VERIFY_USAGE)
    repo_root = Path(values.get("--repo-root", ["."])[-1])
    model = values.get("--model", [None])[-1]
    report = check_readiness(
        repo_root, changed_ids=values.get("--changed"), model=model, seed=seed
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report)))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _feedback(tokens):
    try:
        values, positional = _parse(tokens, {"--repo-root"})
        if not positional:
            raise _UsageError("missing <component-id>")
        if len(positional) > 1:
            raise _UsageError(f"unknown argument: {positional[1]}")
    except _UsageError as exc:
        return _usage_error(exc, FEEDBACK_USAGE)
    repo_root = Path(values.get("--repo-root", ["."])[-1])
    ids = last_requirement_failures(positional[0], repo_root)
    if ids:
        print(",".join(ids))
    return 0


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:1] == ["verify"]:
        return _verify(argv[1:])
    if argv[:2] == ["track", "feedback"]:
        return _feedback(argv[2:])
    cause = f"unknown command: {' '.join(argv)}" if argv else "missing command"
    return _usage_error(cause, VERIFY_USAGE + "\n" + FEEDBACK_USAGE)
