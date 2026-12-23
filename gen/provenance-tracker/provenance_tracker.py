"""provenance-tracker: `hotdocs verify` readiness and `AttemptRecord` history.

`check_readiness` answers "would a merge pass right now" over a blast
radius or the whole corpus; `write_attempt_record` and
`last_requirement_failures` keep and read the local-only history of
`hotdocs generate` attempts under `.hotdocs/attempts/<component_id>/`.
"""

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

DASH = "\u2014"

VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--rerun=<P-id>...] [--rerun-on-env-drift] "
    "[--repo-root=<dir>] [--format=json|text]"
)
FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"

_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)


# ---------------------------------------------------------------------------
# JSON conversion (specs/architecture/json-values.md)
# ---------------------------------------------------------------------------


def to_json(value):
    """Convert `value` to plain JSON values, by the first rule that applies."""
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
    if callable(getattr(value, "to_dict", None)):
        return to_json(value.to_dict())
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


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _fields(obj):
    """A plain dict of a result's own fields."""
    if isinstance(obj, Mapping):
        return dict(obj)
    return {key: item for key, item in vars(obj).items() if not key.startswith("_")}


def _tool_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent


def _load_dependency(slug, repo_root):
    """Load `gen/<slug>/` from `repo_root`, else from the tool root (D199)."""
    module_name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module_name}.py"
    if not path.is_file():
        path = base / module_name / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        module_name,
        path,
        submodule_search_locations=[str(path.parent)] if path.name == "__init__.py" else None,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _frontmatter(path):
    match = _FRONTMATTER.match(path.read_text(encoding="utf-8"))
    data = yaml.safe_load(match.group(1)) if match else None
    return data if isinstance(data, dict) else {}


def _component_frontmatters(repo_root):
    """The frontmatter of every `specs/components/*/component.md`, by path."""
    paths = sorted((Path(repo_root) / "specs" / "components").glob("*/component.md"))
    return [_frontmatter(path) for path in paths]


def _realizes(frontmatter):
    value = frontmatter.get("realizes") or []
    if isinstance(value, str):
        return [value]
    return list(value)


def _changes(result):
    changes = list(_get(result, "environment_changes") or [])
    if not changes:
        return "no details"
    if len(changes) > 5:
        return "; ".join(changes[:5]) + f"; and {len(changes) - 5} more"
    return "; ".join(changes)


def _failing_requirements(report):
    results = _get(report, "requirement_results") or {}
    return sorted(rid for rid, verdict in results.items() if verdict == "fail")


def _miss_reason(cid, result):
    """R-TRACK-017: the one entry a non-sealed component's miss adds."""
    reason = _get(result, "reason")
    if reason == "environment differs":
        return (
            f"{cid}: environment differs ({_changes(result)}) {DASH} "
            f"hotdocs generate {cid} re-verifies the committed code"
        )
    if reason == "environment unavailable":
        error = _get(result, "environment_error")
        error = "unknown error" if error is None else error
        return (
            f"{cid}: environment unavailable ({error}) {DASH} the record was not "
            "compared; run hotdocs verify again once the environment works"
        )
    reason = "unknown reason" if reason is None else reason
    return (
        f"{cid}: no provenance for current spec state ({reason}) {DASH} "
        f"run hotdocs generate {cid}"
    )


def _hit_failures(result):
    parts = []
    report = _get(result, "verification_report")
    if _get(report, "overall") != "pass":
        fails = _failing_requirements(report)
        parts.append("verification failed" + (f" ({', '.join(fails)})" if fails else ""))
    if _get(_get(result, "license_scan"), "blocked") is True:
        parts.append("license_scan blocked")
    return "; ".join(parts)


def _capability_reason(cap, scenario_report, failed_prefix):
    entry = _get(scenario_report, cap)
    if _get(entry, "overall") == "pass":
        return None
    scenarios = _get(entry, "scenarios") or []
    if not scenarios:
        return (
            f"{cap}: has no capability scenarios; add a CS- scenario to its "
            "file under specs/product/"
        )
    ids = ", ".join(_get(s, "id") for s in scenarios if _get(s, "result") == "fail")
    return f"{failed_prefix}{ids}"


# ---------------------------------------------------------------------------
# check_readiness (R-TRACK-009/010/011/012/016/017/018/019/020)
# ---------------------------------------------------------------------------


def check_readiness(
    repo_root,
    changed_ids=None,
    model=None,
    seed=0,
    llm_backend=None,
    *,
    rerun_on_env_drift=False,
    rerun=None,
):
    loaded = {}

    def dep(slug):
        if slug not in loaded:
            loaded[slug] = _load_dependency(slug, repo_root)
        return loaded[slug]

    components = {}
    capabilities = {}
    reasons = []
    report = {
        "scope": "blast-radius" if changed_ids else "whole-corpus",
        "ready": False,
        "components": components,
        "capabilities": capabilities,
        "secret_scan": None,
        "not_ready_reasons": reasons,
    }
    frontmatters = _component_frontmatters(repo_root)

    if changed_ids:
        blast = dep("impact-analyzer").compute_blast_radius(list(changed_ids), repo_root)
        error = _get(blast, "precondition_error")
        if error is not None:
            reasons.append(f"blast radius unavailable: {error}")
            return report
        scope = [_get(entry, "component_id") for entry in _get(blast, "impacted") or []]
    else:
        scope = [fm["id"] for fm in frontmatters if fm.get("id") is not None]

    # -- components ---------------------------------------------------------
    for cid in scope:
        checker = dep("provenance-checker")
        if checker.current_sealed_key(cid, repo_root) is not None:
            sealed = checker.check_sealed_provenance(cid, repo_root)
            components[cid] = sealed
            if not _get(sealed, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(sealed, 'reason')} {DASH} "
                    f"run hotdocs generate {cid}"
                )
            continue
        try:
            key = checker.current_provenance_key(cid, repo_root)
        except Exception as exc:
            text = f"spec bundle unavailable: {exc}"
            components[cid] = {"hit": False, "reason": text}
            reasons.append(f"{cid}: {text}")
            continue
        result = checker.check_provenance(
            cid,
            _get(key, "spec_bundle_hash"),
            _get(key, "gate_versions"),
            repo_root,
            _get(key, "spec_bundle_parts"),
        )
        components[cid] = result
        if _get(result, "hit"):
            failed = _hit_failures(result)
            if failed:
                reasons.append(f"{cid}: {failed}")
            continue
        if rerun_on_env_drift and _get(result, "reason") == "environment differs":
            verification = dep("verifier-orchestrator").verify(cid, repo_root)
            license_scan = dep("license-scanner").scan(cid, repo_root)
            entry = _fields(result)
            entry["rerun"] = {"verification_report": verification, "license_scan": license_scan}
            components[cid] = entry
            what = None
            if _get(verification, "overall") != "pass":
                fails = _failing_requirements(verification)
                what = "verification" + (f" ({', '.join(fails)})" if fails else "")
            elif _get(license_scan, "blocked") is True:
                what = "license_scan"
            if what:
                reasons.append(
                    f"{cid}: environment differs ({_changes(result)}) {DASH} "
                    f"failed when run again here: {what}"
                )
            continue
        reasons.append(_miss_reason(cid, result))

    # -- capabilities -------------------------------------------------------
    def judge(cap, result):
        capabilities[cap] = result
        text = _capability_reason(
            cap,
            _get(result, "capability_scenario_report"),
            f"{cap}: capability scenarios failed: ",
        )
        if text:
            reasons.append(text)

    in_scope = set(scope)
    cap_ids = {p for fm in frontmatters if fm.get("id") in in_scope for p in _realizes(fm)}
    rerun_ids = set(rerun or [])
    for cap in sorted(cap_ids | rerun_ids):
        verifier = dep("capability-scenario-verifier")
        if cap in rerun_ids:
            judge(cap, verifier.run_capability_gates(
                cap, repo_root, model, seed, llm_backend, rerun=True))
            continue
        checked = verifier.check_capability_provenance(cap, repo_root)
        if _get(checked, "hit"):
            judge(cap, checked)
            continue
        reason = _get(checked, "reason")
        if reason == "environment differs" and rerun_on_env_drift:
            scenario_report = verifier.rerun_capability_scenarios(cap, repo_root)
            entry = _fields(checked)
            entry["rerun"] = {"capability_scenario_report": scenario_report}
            capabilities[cap] = entry
            text = _capability_reason(
                cap,
                scenario_report,
                f"{cap}: environment differs ({_changes(checked)}) {DASH} "
                "scenarios failed when run again here: ",
            )
            if text:
                reasons.append(text)
            continue
        if model is None:
            capabilities[cap] = checked
            if reason == "environment differs":
                reasons.append(
                    f"{cap}: environment differs ({_changes(checked)}) {DASH} pass "
                    "--model for a fresh run, or --rerun-on-env-drift to run its "
                    "committed tests here"
                )
            else:
                reasons.append(f"{cap}: needs a fresh run; pass --model")
            continue
        judge(cap, verifier.run_capability_gates(cap, repo_root, model, seed, llm_backend))

    # -- repository secret scan (R-TRACK-016) -------------------------------
    if scope:
        try:
            scan = dep("secret-scanner").scan(repo_root)
        except Exception as exc:
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            to_dict = getattr(scan, "to_dict", None)
            report["secret_scan"] = scan.to_dict() if callable(to_dict) else scan
            if _get(scan, "flagged"):
                matches = ", ".join(
                    f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                    for m in _get(scan, "matches") or []
                )
                reasons.append(f"secret_scan flagged: {matches}")

    report["ready"] = not reasons
    return report


# ---------------------------------------------------------------------------
# Attempt records (R-TRACK-004/007/008)
# ---------------------------------------------------------------------------


def write_attempt_record(
    component_id,
    generation_result,
    verification_report,
    spec_bundle_hash,
    repo_root,
):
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
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2))
    return record


def last_requirement_failures(component_id, repo_root):
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        verification = json.loads(path.read_text(encoding="utf-8")).get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        failures = []
        for rid, verdict in (verification.get("requirement_results") or {}).items():
            if verdict != "fail":
                continue
            unpassed = [
                c for c in criteria
                if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if unpassed and all(
                c.get("failure_origin") in ("test", "environment") for c in unpassed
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
    opts = {}
    positionals = []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in value_flags:
            if not eq:
                if i + 1 >= len(args) or args[i + 1].startswith("--"):
                    raise _UsageError(f"{name} needs a value")
                i += 1
                value = args[i]
            opts.setdefault(name, []).append(value)
        elif token in bool_flags:
            opts[token] = [True]
        elif token.startswith("-"):
            raise _UsageError(f"unknown argument {token}")
        else:
            positionals.append(token)
        i += 1
    return opts, positionals


def _last(opts, name, default=None):
    return opts[name][-1] if name in opts else default


def _usage_error(cause, usage):
    print(f"usage error: {cause}", file=sys.stderr)
    print(usage, file=sys.stderr)
    return 2


def _main_verify(args):
    opts, positionals = _parse(
        args,
        {"--changed", "--model", "--seed", "--rerun", "--repo-root", "--format"},
        {"--rerun-on-env-drift"},
    )
    if positionals:
        raise _UsageError(f"unknown argument {positionals[0]}")
    model = _last(opts, "--model")
    if model is not None and (not model.strip() or model.startswith("-")):
        raise _UsageError(f"--model needs a model id, not {model!r}")
    seed_text = _last(opts, "--seed", "0")
    try:
        seed = int(seed_text)
    except ValueError:
        raise _UsageError(f"--seed must be an integer, not {seed_text!r}") from None
    fmt = _last(opts, "--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"--format must be json or text, not {fmt!r}")
    repo_root = Path(_last(opts, "--repo-root", "."))
    reruns = opts.get("--rerun", [])
    if reruns:
        if model is None:
            raise _UsageError("--rerun needs --model")
        realized = {p for fm in _component_frontmatters(repo_root) for p in _realizes(fm)}
        for cap in reruns:
            if cap not in realized:
                raise _UsageError(f"no component realizes {cap}")
    kwargs = {"rerun_on_env_drift": "--rerun-on-env-drift" in opts}
    if reruns:
        kwargs["rerun"] = reruns
    report = check_readiness(
        repo_root,
        changed_ids=opts.get("--changed") or None,
        model=model,
        seed=seed,
        **kwargs,
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _main_feedback(args):
    opts, positionals = _parse(args, {"--repo-root"}, set())
    if not positionals:
        raise _UsageError("missing <component-id>")
    if len(positionals) > 1:
        raise _UsageError(f"unknown argument {positionals[1]}")
    failures = last_requirement_failures(
        positionals[0], Path(_last(opts, "--repo-root", "."))
    )
    if failures:
        print(",".join(failures))
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["verify"]:
        command, rest, usage = _main_verify, args[1:], VERIFY_USAGE
    elif args[:2] == ["track", "feedback"]:
        command, rest, usage = _main_feedback, args[2:], FEEDBACK_USAGE
    else:
        return _usage_error(
            f"expected verify or track feedback, not {args[:2]!r}",
            f"{VERIFY_USAGE}\n{FEEDBACK_USAGE}",
        )
    try:
        return command(rest)
    except _UsageError as exc:
        return _usage_error(str(exc), usage)


if __name__ == "__main__":
    raise SystemExit(main())
