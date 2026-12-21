"""Provenance tracker: readiness checks (`hotdocs verify`) and attempt records."""

from __future__ import annotations

import dataclasses
import enum
import importlib.util
import json
import math
import secrets
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path, PurePath

import yaml

VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--rerun-on-env-drift] [--repo-root=<dir>] [--format=json|text]"
)
FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"

_DASH = "\u2014"
_PCR_FIELDS = (
    "hit",
    "reason",
    "verification_report",
    "license_scan",
    "secret_scan",
    "environment_changes",
)


# ---------------------------------------------------------------------------
# helpers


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


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent.parent


def _load(slug: str, module_name: str, repo_root) -> object:
    """Load a dependency afresh from repo_root, else from the tool root."""
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module_name}.py"
    kwargs = {}
    if not path.is_file():
        path = base / module_name / "__init__.py"
        kwargs["submodule_search_locations"] = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(module_name, path, **kwargs)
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


def _corpus(repo_root) -> list:
    """(component id, realizes list) for every specs/components/*/component.md."""
    comp_dir = Path(repo_root) / "specs" / "components"
    found = []
    if not comp_dir.is_dir():
        return found
    for d in sorted(comp_dir.iterdir()):
        md = d / "component.md"
        if not md.is_file():
            continue
        fm = _frontmatter(md)
        cid = fm.get("id")
        if cid is None:
            continue
        realizes = fm.get("realizes") or []
        if isinstance(realizes, str):
            realizes = [realizes]
        found.append((cid, list(realizes)))
    return found


def _changes_text(result) -> str:
    changes = [str(c) for c in (_get(result, "environment_changes") or [])]
    if not changes:
        return "no details"
    if len(changes) > 5:
        return "; ".join(changes[:5]) + f"; and {len(changes) - 5} more"
    return "; ".join(changes)


def _failing_rids(report) -> list:
    rr = _get(report, "requirement_results") or {}
    return sorted(rid for rid, status in rr.items() if status == "fail")


def _result_fields(result) -> dict:
    if isinstance(result, Mapping):
        return dict(result)
    return {name: _get(result, name) for name in _PCR_FIELDS}


# ---------------------------------------------------------------------------
# check_readiness


def check_readiness(
    repo_root: Path,
    changed_ids: list | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
    *,
    rerun_on_env_drift: bool = False,
) -> dict:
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

    corpus = None
    if changed_ids:
        impact_analyzer = _load("impact-analyzer", "impact_analyzer", repo_root)
        blast = impact_analyzer.compute_blast_radius(list(changed_ids), repo_root)
        error = _get(blast, "precondition_error")
        if error is not None:
            reasons.append(f"blast radius unavailable: {error}")
            return report
        scope_ids = [_get(entry, "component_id") for entry in (_get(blast, "impacted") or [])]
    else:
        corpus = _corpus(repo_root)
        scope_ids = [cid for cid, _ in corpus]

    if not scope_ids:
        report["ready"] = True
        return report

    loaded: dict = {}

    def dep(slug, module_name):
        if slug not in loaded:
            loaded[slug] = _load(slug, module_name, repo_root)
        return loaded[slug]

    checker = dep("provenance-checker", "provenance_checker")

    for cid in scope_ids:
        sealed_key = checker.current_sealed_key(cid, repo_root)
        if sealed_key is not None:
            sealed = checker.check_sealed_provenance(cid, repo_root)
            components[cid] = sealed
            if not _get(sealed, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(sealed, 'reason')} {_DASH} "
                    f"run hotdocs generate {cid}"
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
        components[cid] = result

        if not _get(result, "hit"):
            reason = _get(result, "reason")
            if reason == "environment differs" and rerun_on_env_drift:
                orchestrator = dep("verifier-orchestrator", "verifier_orchestrator")
                vreport = orchestrator.verify(cid, repo_root)
                scanner = dep("license-scanner", "license_scanner")
                lscan = scanner.scan(cid, repo_root)
                entry = _result_fields(result)
                entry["rerun"] = {"verification_report": vreport, "license_scan": lscan}
                components[cid] = entry
                if _get(vreport, "overall") != "pass":
                    rids = _failing_rids(vreport)
                    what = "verification" + (f" ({', '.join(rids)})" if rids else "")
                elif _get(lscan, "blocked") is True:
                    what = "license_scan"
                else:
                    continue
                reasons.append(
                    f"{cid}: environment differs ({_changes_text(result)}) {_DASH} "
                    f"failed when run again here: {what}"
                )
            elif reason == "environment differs":
                reasons.append(
                    f"{cid}: environment differs ({_changes_text(result)}) {_DASH} "
                    f"hotdocs generate {cid} re-verifies the committed code"
                )
            else:
                shown = reason if reason is not None else "unknown reason"
                reasons.append(
                    f"{cid}: no provenance for current spec state ({shown}) {_DASH} "
                    f"run hotdocs generate {cid}"
                )
            continue

        failed = []
        vreport = _get(result, "verification_report")
        if _get(vreport, "overall") != "pass":
            rids = _failing_rids(vreport)
            failed.append("verification failed" + (f" ({', '.join(rids)})" if rids else ""))
        if _get(_get(result, "license_scan"), "blocked"):
            failed.append("license_scan blocked")
        if failed:
            reasons.append(f"{cid}: " + "; ".join(failed))

    # Capabilities whose realizes-set intersects the scope.
    if corpus is None:
        corpus = _corpus(repo_root)
    scope_set = set(scope_ids)
    intersecting = set()
    for cid, realizes in corpus:
        if cid in scope_set:
            intersecting.update(realizes)

    if intersecting:
        verifier = dep("capability-scenario-verifier", "capability_scenario_verifier")
        for cap in sorted(intersecting):
            cap_result = verifier.check_capability_provenance(cap, repo_root)
            if not _get(cap_result, "hit"):
                if model is None:
                    capabilities[cap] = cap_result
                    reasons.append(f"{cap}: needs a fresh run; pass --model")
                    continue
                cap_result = verifier.run_capability_gates(
                    cap, repo_root, model, seed, llm_backend
                )
            capabilities[cap] = cap_result
            cap_entry = _get(_get(cap_result, "capability_scenario_report"), cap)
            if _get(cap_entry, "overall") != "pass":
                scenarios = _get(cap_entry, "scenarios") or []
                if not scenarios:
                    reasons.append(
                        f"{cap}: has no capability scenarios; add a CS- scenario "
                        f"to its file under specs/product/"
                    )
                else:
                    ids = [
                        str(_get(s, "id")) for s in scenarios if _get(s, "result") == "fail"
                    ]
                    reasons.append(f"{cap}: capability scenarios failed: {', '.join(ids)}")

    # One fresh repository secret scan.
    try:
        secret_scanner = _load("secret-scanner", "secret_scanner", repo_root)
        scan_result = secret_scanner.scan(repo_root)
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
# attempt records


def write_attempt_record(
    component_id: str,
    generation_result,
    verification_report,
    spec_bundle_hash: str,
    repo_root: Path,
) -> dict:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    attempt_id = f"{timestamp}-{secrets.token_hex(3)}"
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
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")
    return record


def last_requirement_failures(component_id: str, repo_root: Path) -> list:
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    if not directory.is_dir():
        return []
    candidates = []
    for path in directory.glob("*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("verification") is None:
            continue
        candidates.append(
            ((str(record.get("timestamp") or ""), path.stat().st_mtime_ns, path.name), record)
        )
    if not candidates:
        return []
    candidates.sort(key=lambda item: item[0])
    verification = candidates[-1][1]["verification"]
    results = verification.get("requirement_results") or {}
    criteria = verification.get("criteria") or []
    failures = []
    for rid, status in results.items():
        if status != "fail":
            continue
        failing = [c for c in criteria if c.get("covers") == rid and c.get("result") != "pass"]
        if failing and all(
            c.get("failure_origin") in ("test", "environment") for c in failing
        ):
            continue
        failures.append(rid)
    return sorted(failures)


# ---------------------------------------------------------------------------
# CLI


def _usage_error(cause: str, usage: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(usage, file=sys.stderr)
    return 2


def _main_verify(tokens: list) -> int:
    changed: list = []
    model = None
    seed = 0
    repo_root = "."
    fmt = "text"
    rerun = False
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token == "--rerun-on-env-drift":
            rerun = True
            i += 1
            continue
        name, eq, value = token.partition("=")
        if name not in ("--changed", "--model", "--seed", "--repo-root", "--format"):
            return _usage_error(f"unknown argument: {token}", VERIFY_USAGE)
        if eq:
            i += 1
        else:
            if i + 1 >= len(tokens):
                return _usage_error(f"{name} needs a value", VERIFY_USAGE)
            value = tokens[i + 1]
            i += 2
        if name == "--changed":
            changed.append(value)
        elif name == "--model":
            model = value
        elif name == "--seed":
            try:
                seed = int(value)
            except ValueError:
                return _usage_error(f"--seed must be an integer: {value}", VERIFY_USAGE)
        elif name == "--repo-root":
            repo_root = value
        else:
            if value not in ("json", "text"):
                return _usage_error(f"invalid --format: {value}", VERIFY_USAGE)
            fmt = value

    report = check_readiness(
        Path(repo_root),
        changed_ids=changed or None,
        model=model,
        seed=seed,
        rerun_on_env_drift=rerun,
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _main_feedback(tokens: list) -> int:
    component_id = None
    repo_root = "."
    i = 0
    while i < len(tokens):
        token = tokens[i]
        name, eq, value = token.partition("=")
        if name == "--repo-root":
            if eq:
                i += 1
            else:
                if i + 1 >= len(tokens):
                    return _usage_error("--repo-root needs a value", FEEDBACK_USAGE)
                value = tokens[i + 1]
                i += 2
            repo_root = value
            continue
        if token.startswith("-") or component_id is not None:
            return _usage_error(f"unknown argument: {token}", FEEDBACK_USAGE)
        component_id = token
        i += 1
    if component_id is None:
        return _usage_error("missing <component-id>", FEEDBACK_USAGE)
    failures = last_requirement_failures(component_id, Path(repo_root))
    if failures:
        print(",".join(failures))
    return 0


def main(argv: list | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:1] == ["verify"]:
        return _main_verify(argv[1:])
    if argv[:2] == ["track", "feedback"]:
        return _main_feedback(argv[2:])
    first = " ".join(argv[:2]) if argv else "nothing"
    print(f"usage error: unknown command: {first}", file=sys.stderr)
    print(VERIFY_USAGE, file=sys.stderr)
    print(FEEDBACK_USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
