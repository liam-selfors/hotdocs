"""Provenance tracker: `hotdocs verify` readiness checks and attempt records."""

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

DASH = "\u2014"

VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--rerun=<P-id>...] [--rerun-on-env-drift] "
    "[--repo-root=<dir>] [--format=json|text]"
)
FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get(obj, name, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def to_json(value):
    """Convert a value to plain JSON values (specs/architecture/json-values.md)."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): to_json(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        items = [to_json(v) for v in value]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True))
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return to_json(value.value)
    if callable(getattr(value, "to_dict", None)):
        return to_json(value.to_dict())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: to_json(getattr(value, f.name))
            for f in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            k: to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _fields(obj):
    """A plain dict of a result's fields."""
    if isinstance(obj, Mapping):
        return dict(obj)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: getattr(obj, f.name) for f in dataclasses.fields(obj)}
    return {k: v for k, v in vars(obj).items() if not k.startswith("_")}


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent


def _load(slug: str, module_name: str, repo_root) -> object:
    """Load a dependency module from <repo_root>/gen/<slug>/, else the tool root's."""
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    flat = directory / f"{module_name}.py"
    if flat.is_file():
        spec = importlib.util.spec_from_file_location(module_name, flat)
    else:
        pkg = directory / module_name
        spec = importlib.util.spec_from_file_location(
            module_name, pkg / "__init__.py", submodule_search_locations=[str(pkg)]
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _frontmatter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            data = yaml.safe_load("\n".join(lines[1:i]))
            return data if isinstance(data, dict) else {}
    return {}


def _corpus_components(repo_root) -> list:
    """(component id, realizes list) for every specs/components/*/component.md."""
    out = []
    base = Path(repo_root) / "specs" / "components"
    for md in sorted(base.glob("*/component.md")):
        fm = _frontmatter(md)
        cid = fm.get("id")
        if cid:
            out.append((cid, list(fm.get("realizes") or [])))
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
    return sorted(rid for rid, v in results.items() if v == "fail")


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
    attempt_id = f"{timestamp}-{now.microsecond:06d}"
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
    (directory / f"{attempt_id}.json").write_text(
        json.dumps(record, indent=2), encoding="utf-8"
    )
    return record


def last_requirement_failures(component_id: str, repo_root: Path) -> list:
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        record = json.loads(path.read_text(encoding="utf-8"))
        verification = record.get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        out = []
        for rid, value in (verification.get("requirement_results") or {}).items():
            if value != "fail":
                continue
            failing = [
                c for c in criteria
                if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if failing and all(
                c.get("failure_origin", "implementation") in ("test", "environment")
                for c in failing
            ):
                continue
            out.append(rid)
        return out
    return []


# ---------------------------------------------------------------------------
# Readiness
# ---------------------------------------------------------------------------


def check_readiness(
    repo_root: Path,
    changed_ids: list | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
    *,
    rerun_on_env_drift: bool = False,
    rerun: list | None = None,
) -> dict:
    loaded: dict = {}

    def need(slug: str):
        if slug not in loaded:
            loaded[slug] = _load(slug, slug.replace("-", "_"), repo_root)
        return loaded[slug]

    components: dict = {}
    capabilities: dict = {}
    reasons: list = []
    report = {
        "scope": "blast-radius" if changed_ids else "whole-corpus",
        "ready": False,
        "components": components,
        "capabilities": capabilities,
        "secret_scan": None,
        "not_ready_reasons": reasons,
    }

    corpus = _corpus_components(repo_root)
    if changed_ids:
        ia = need("impact-analyzer")
        blast = ia.compute_blast_radius(list(changed_ids), repo_root)
        error = _get(blast, "precondition_error")
        if error is not None:
            reasons.append(f"blast radius unavailable: {error}")
            return report
        scope_ids = [_get(e, "component_id") for e in (_get(blast, "impacted") or [])]
    else:
        scope_ids = [cid for cid, _ in corpus]

    # --- components -------------------------------------------------------
    for cid in scope_ids:
        pc = need("provenance-checker")
        sealed_key = pc.current_sealed_key(cid, repo_root)
        if sealed_key is not None:
            result = pc.check_sealed_provenance(cid, repo_root)
            components[cid] = result
            if not _get(result, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(result, 'reason')} {DASH} "
                    f"run hotdocs generate {cid}"
                )
            continue
        try:
            key = pc.current_provenance_key(cid, repo_root)
        except Exception as exc:
            components[cid] = {"hit": False, "reason": f"spec bundle unavailable: {exc}"}
            reasons.append(f"{cid}: spec bundle unavailable: {exc}")
            continue
        result = pc.check_provenance(
            cid, _get(key, "spec_bundle_hash"), _get(key, "gate_versions"), repo_root
        )
        if _get(result, "hit"):
            components[cid] = result
            vr = _get(result, "verification_report")
            ls = _get(result, "license_scan")
            parts = []
            if _get(vr, "overall") != "pass":
                rids = _failed_rids(vr)
                parts.append(
                    "verification failed" + (f" ({', '.join(rids)})" if rids else "")
                )
            if _get(ls, "blocked") is True:
                parts.append("license_scan blocked")
            if parts:
                reasons.append(f"{cid}: " + "; ".join(parts))
            continue
        reason = _get(result, "reason")
        if reason == "environment differs" and rerun_on_env_drift:
            vreport = need("verifier-orchestrator").verify(cid, repo_root)
            lscan = need("license-scanner").scan(cid, repo_root)
            entry = _fields(result)
            entry["rerun"] = {"verification_report": vreport, "license_scan": lscan}
            components[cid] = entry
            if _get(vreport, "overall") != "pass":
                rids = _failed_rids(vreport)
                what = "verification" + (f" ({', '.join(rids)})" if rids else "")
            elif _get(lscan, "blocked") is True:
                what = "license_scan"
            else:
                continue
            reasons.append(
                f"{cid}: environment differs ({_changes(result)}) {DASH} "
                f"failed when run again here: {what}"
            )
            continue
        components[cid] = result
        if reason == "environment differs":
            reasons.append(
                f"{cid}: environment differs ({_changes(result)}) {DASH} "
                f"hotdocs generate {cid} re-verifies the committed code"
            )
        else:
            shown = reason if reason is not None else "unknown reason"
            reasons.append(
                f"{cid}: no provenance for current spec state ({shown}) {DASH} "
                f"run hotdocs generate {cid}"
            )

    # --- capabilities -----------------------------------------------------
    in_scope = set(scope_ids)
    scope_caps = set()
    for cid, realizes in corpus:
        if cid in in_scope:
            scope_caps.update(realizes)
    rerun_ids = set(rerun or [])

    def judge(pid, result):
        cap = _get(_get(result, "capability_scenario_report"), pid)
        if _get(cap, "overall") == "pass":
            return
        scenarios = _get(cap, "scenarios") or []
        if not scenarios:
            reasons.append(
                f"{pid}: has no capability scenarios; add a CS- scenario to its "
                "file under specs/product/"
            )
            return
        ids = [_get(s, "id") for s in scenarios if _get(s, "result") == "fail"]
        reasons.append(f"{pid}: capability scenarios failed: {', '.join(ids)}")

    for pid in sorted(scope_caps | rerun_ids):
        csv = need("capability-scenario-verifier")
        if pid in rerun_ids:
            result = csv.run_capability_gates(
                pid, repo_root, model, seed, llm_backend, rerun=True
            )
            capabilities[pid] = result
            judge(pid, result)
            continue
        result = csv.check_capability_provenance(pid, repo_root)
        reason = _get(result, "reason")
        if _get(result, "hit"):
            capabilities[pid] = result
            judge(pid, result)
        elif reason == "environment differs" and rerun_on_env_drift:
            rreport = csv.rerun_capability_scenarios(pid, repo_root)
            entry = _fields(result)
            entry["rerun"] = {"capability_scenario_report": rreport}
            capabilities[pid] = entry
            cap = _get(rreport, pid)
            if _get(cap, "overall") != "pass":
                scenarios = _get(cap, "scenarios") or []
                if not scenarios:
                    reasons.append(
                        f"{pid}: has no capability scenarios; add a CS- scenario "
                        "to its file under specs/product/"
                    )
                else:
                    ids = [_get(s, "id") for s in scenarios if _get(s, "result") == "fail"]
                    reasons.append(
                        f"{pid}: environment differs ({_changes(result)}) {DASH} "
                        f"scenarios failed when run again here: {', '.join(ids)}"
                    )
        elif model is None:
            capabilities[pid] = result
            if reason == "environment differs":
                reasons.append(
                    f"{pid}: environment differs ({_changes(result)}) {DASH} "
                    "pass --model for a fresh run, or --rerun-on-env-drift to run "
                    "its committed tests here"
                )
            else:
                reasons.append(f"{pid}: needs a fresh run; pass --model")
        else:
            result = csv.run_capability_gates(pid, repo_root, model, seed, llm_backend)
            capabilities[pid] = result
            judge(pid, result)

    # --- repository secret scan -------------------------------------------
    if scope_ids:
        try:
            scan_result = need("secret-scanner").scan(repo_root)
        except Exception as exc:
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            to_dict = getattr(scan_result, "to_dict", None)
            report["secret_scan"] = to_dict() if callable(to_dict) else scan_result
            if _get(scan_result, "flagged"):
                matches = _get(scan_result, "matches") or []
                reasons.append(
                    "secret_scan flagged: "
                    + ", ".join(
                        f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                        for m in matches
                    )
                )

    report["ready"] = not reasons
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _usage(cause: str, *usage_lines: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    for line in usage_lines:
        print(line, file=sys.stderr)
    return 2


def _verify_main(args: list) -> int:
    value_flags = ("--changed", "--model", "--seed", "--rerun", "--repo-root", "--format")
    values: dict = {flag: [] for flag in value_flags}
    drift = False
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--rerun-on-env-drift":
            drift = True
            i += 1
            continue
        name, eq, val = tok.partition("=")
        if name not in value_flags:
            return _usage(f"unknown argument: {tok}", VERIFY_USAGE)
        if eq:
            i += 1
        else:
            if i + 1 >= len(args) or args[i + 1].startswith("--"):
                return _usage(f"{name} needs a value", VERIFY_USAGE)
            val = args[i + 1]
            i += 2
        values[name].append(val)

    seed = 0
    if values["--seed"]:
        raw = values["--seed"][-1]
        try:
            seed = int(raw)
        except ValueError:
            return _usage(f"--seed must be an integer, not {raw!r}", VERIFY_USAGE)
    fmt = values["--format"][-1] if values["--format"] else "text"
    if fmt not in ("json", "text"):
        return _usage(f"--format must be json or text, not {fmt!r}", VERIFY_USAGE)
    model = values["--model"][-1] if values["--model"] else None
    if model is not None and (not model.strip() or model.startswith("-")):
        return _usage(f"--model needs a model id, not {model!r}", VERIFY_USAGE)
    repo_root = Path(values["--repo-root"][-1]) if values["--repo-root"] else Path.cwd()
    rerun = values["--rerun"]
    if rerun:
        if model is None:
            return _usage("--rerun needs --model", VERIFY_USAGE)
        realized = set()
        for _, realizes in _corpus_components(repo_root):
            realized.update(realizes)
        for pid in rerun:
            if pid not in realized:
                return _usage(f"no component realizes {pid}", VERIFY_USAGE)

    kwargs = {"rerun_on_env_drift": drift}
    if rerun:
        kwargs["rerun"] = list(rerun)
    report = check_readiness(
        repo_root, values["--changed"] or None, model, seed, **kwargs
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _feedback_main(args: list) -> int:
    component_id = None
    repo_root = None
    i = 0
    while i < len(args):
        tok = args[i]
        name, eq, val = tok.partition("=")
        if name == "--repo-root":
            if eq:
                i += 1
            else:
                if i + 1 >= len(args) or args[i + 1].startswith("--"):
                    return _usage("--repo-root needs a value", FEEDBACK_USAGE)
                val = args[i + 1]
                i += 2
            repo_root = val
            continue
        if tok.startswith("-") or component_id is not None:
            return _usage(f"unknown argument: {tok}", FEEDBACK_USAGE)
        component_id = tok
        i += 1
    if component_id is None:
        return _usage("missing <component-id>", FEEDBACK_USAGE)
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    failures = last_requirement_failures(component_id, root)
    if failures:
        print(",".join(failures))
    return 0


def main(argv: list | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:1] == ["verify"]:
        return _verify_main(argv[1:])
    if argv[:2] == ["track", "feedback"]:
        return _feedback_main(argv[2:])
    cause = f"unknown command: {' '.join(argv[:2])}" if argv else "missing command"
    return _usage(cause, VERIFY_USAGE, FEEDBACK_USAGE)


if __name__ == "__main__":
    sys.exit(main())
