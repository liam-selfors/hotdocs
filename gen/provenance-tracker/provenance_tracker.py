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

_VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text]"
)
_FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"
_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text] | "
    "hotdocs track feedback <component-id> [--repo-root=<dir>]"
)


class _AttrDict(dict):
    """A dict whose keys are also readable as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


class VerifyReport(_AttrDict):
    pass


class AttemptRecord(_AttrDict):
    pass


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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get(obj, key, default=None):
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(slug, module_name, repo_root):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module_name}.py"
    if not path.is_file():
        path = base / module_name / "__init__.py"
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _frontmatter(path):
    text = path.read_text(encoding="utf-8")
    _, block, _ = text.split("---", 2)
    return yaml.safe_load(block) or {}


def _component_frontmatters(root):
    return [
        _frontmatter(p)
        for p in sorted((root / "specs" / "components").glob("*/component.md"))
    ]


def _miss_reason(cid, result):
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
            f"{cid}: environment differs ({text}) \u2014 "
            f"hotdocs generate {cid} re-verifies the committed code"
        )
    if reason is None:
        reason = "unknown reason"
    return (
        f"{cid}: no provenance for current spec state ({reason}) \u2014 "
        f"run hotdocs generate {cid}"
    )


# ---------------------------------------------------------------------------
# check_readiness (R-TRACK-009/010/011/012/016/017)
# ---------------------------------------------------------------------------


def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):
    root = Path(repo_root)
    components = {}
    capabilities = {}
    secret_scan = None
    reasons = []

    if changed_ids:
        scope = "blast-radius"
        impact = _load("impact-analyzer", "impact_analyzer", repo_root)
        blast = impact.compute_blast_radius(list(changed_ids), repo_root)
        error = _get(blast, "precondition_error")
        if error is not None:
            return VerifyReport(
                scope=scope,
                ready=False,
                components={},
                capabilities={},
                secret_scan=None,
                not_ready_reasons=[f"blast radius unavailable: {error}"],
            )
        frontmatters = _component_frontmatters(root)
        component_ids = [
            _get(entry, "component_id") for entry in (_get(blast, "impacted") or [])
        ]
    else:
        scope = "whole-corpus"
        frontmatters = _component_frontmatters(root)
        component_ids = [fm.get("id") for fm in frontmatters]

    if component_ids:
        checker = _load("provenance-checker", "provenance_checker", repo_root)
        for cid in component_ids:
            sealed_key = checker.current_sealed_key(cid, repo_root)
            if sealed_key is None:
                key = checker.current_provenance_key(cid, repo_root)
                result = checker.check_provenance(
                    cid,
                    _get(key, "spec_bundle_hash"),
                    _get(key, "gate_versions"),
                    repo_root,
                )
                components[cid] = result
                if not _get(result, "hit"):
                    reasons.append(_miss_reason(cid, result))
                    continue
                report = _get(result, "verification_report")
                if _get(report, "overall") != "pass":
                    fails = [
                        rid
                        for rid, verdict in (
                            _get(report, "requirement_results") or {}
                        ).items()
                        if verdict == "fail"
                    ]
                    reasons.append(
                        f"{cid}: verification failed"
                        + (f": {', '.join(fails)}" if fails else "")
                    )
                if _get(_get(result, "license_scan"), "blocked"):
                    reasons.append(f"{cid}: license_scan blocked")
            else:
                result = checker.check_sealed_provenance(cid, repo_root)
                components[cid] = result
                if not _get(result, "hit"):
                    reasons.append(
                        f"{cid}: sealed provenance {_get(result, 'reason')} \u2014 "
                        f"run hotdocs generate {cid}"
                    )

    in_scope = set(component_ids)
    capability_ids = sorted(
        {
            cap
            for fm in frontmatters
            if fm.get("id") in in_scope
            for cap in (fm.get("realizes") or [])
        }
    )

    if capability_ids:
        verifier = _load(
            "capability-scenario-verifier", "capability_scenario_verifier", repo_root
        )
        for cap in capability_ids:
            result = verifier.check_capability_provenance(cap, repo_root)
            if not _get(result, "hit"):
                if model is None:
                    capabilities[cap] = result
                    reasons.append(f"{cap}: needs a fresh run; pass --model")
                    continue
                result = verifier.run_capability_gates(
                    cap, repo_root, model, seed, llm_backend
                )
            capabilities[cap] = result
            entry = _get(_get(result, "capability_scenario_report"), cap)
            if _get(entry, "overall") != "pass":
                scenarios = _get(entry, "scenarios") or []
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

    if component_ids:
        try:
            scanner = _load("secret-scanner", "secret_scanner", repo_root)
            scan_result = scanner.scan(repo_root)
            secret_scan = (
                scan_result.to_dict()
                if callable(getattr(scan_result, "to_dict", None))
                else scan_result
            )
        except Exception as exc:
            secret_scan = None
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            if _get(scan_result, "flagged"):
                matches = [
                    f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                    for m in (_get(scan_result, "matches") or [])
                ]
                reasons.append("secret_scan flagged: " + ", ".join(matches))

    return VerifyReport(
        scope=scope,
        ready=not reasons,
        components=components,
        capabilities=capabilities,
        secret_scan=secret_scan,
        not_ready_reasons=reasons,
    )


# ---------------------------------------------------------------------------
# Attempt records (R-TRACK-004/007/008)
# ---------------------------------------------------------------------------


def write_attempt_record(
    component_id, generation_result, verification_report, spec_bundle_hash, repo_root
):
    now = datetime.now(timezone.utc)
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    attempt_id = f"{timestamp}-{now.microsecond:06x}"
    record = AttemptRecord(
        attempt_id=attempt_id,
        component_id=component_id,
        timestamp=timestamp,
        spec_bundle_hash=spec_bundle_hash,
        generation=to_json(generation_result),
        verification=to_json(verification_report),
    )
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as handle:
        handle.write(json.dumps(record, indent=2))
    return record


def last_requirement_failures(component_id, repo_root):
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        record = json.loads(path.read_text(encoding="utf-8"))
        verification = record.get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        failures = []
        for rid, verdict in (verification.get("requirement_results") or {}).items():
            if verdict != "fail":
                continue
            origins = [
                c.get("failure_origin", "implementation")
                for c in criteria
                if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if origins and all(o in ("test", "environment") for o in origins):
                continue
            failures.append(rid)
        return failures
    return []


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class _UsageError(Exception):
    pass


def _parse(tokens, flags, usage):
    opts = {}
    positionals = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        name, sep, value = token.partition("=")
        if name in flags:
            if not sep:
                if i + 1 >= len(tokens):
                    raise _UsageError(f"{name} requires a value", usage)
                i += 1
                value = tokens[i]
            opts.setdefault(name, []).append(value)
        elif token.startswith("-"):
            raise _UsageError(f"unknown argument: {token}", usage)
        else:
            positionals.append(token)
        i += 1
    return opts, positionals


def _verify(tokens):
    opts, positionals = _parse(
        tokens,
        ("--changed", "--model", "--seed", "--repo-root", "--format"),
        _VERIFY_USAGE,
    )
    if positionals:
        raise _UsageError(f"unknown argument: {positionals[0]}", _VERIFY_USAGE)
    seed_text = opts.get("--seed", ["0"])[-1]
    try:
        seed = int(seed_text)
    except ValueError:
        raise _UsageError(
            f"--seed must be an integer, got {seed_text!r}", _VERIFY_USAGE
        ) from None
    fmt = opts.get("--format", ["text"])[-1]
    if fmt not in ("json", "text"):
        raise _UsageError(f"invalid --format: {fmt}", _VERIFY_USAGE)
    report = check_readiness(
        Path(opts.get("--repo-root", ["."])[-1]),
        changed_ids=opts.get("--changed") or None,
        model=opts.get("--model", [None])[-1],
        seed=seed,
    )
    ready = _get(report, "ready")
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _feedback(tokens):
    opts, positionals = _parse(tokens, ("--repo-root",), _FEEDBACK_USAGE)
    if not positionals:
        raise _UsageError("missing <component-id>", _FEEDBACK_USAGE)
    if len(positionals) > 1:
        raise _UsageError(f"unknown argument: {positionals[1]}", _FEEDBACK_USAGE)
    failures = last_requirement_failures(
        positionals[0], Path(opts.get("--repo-root", ["."])[-1])
    )
    if failures:
        print(",".join(failures))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        if argv[:1] == ["verify"]:
            return _verify(argv[1:])
        if argv[:2] == ["track", "feedback"]:
            return _feedback(argv[2:])
        raise _UsageError("expected 'verify' or 'track feedback'", _USAGE)
    except _UsageError as exc:
        print(f"usage error: {exc.args[0]}", file=sys.stderr)
        print(exc.args[1], file=sys.stderr)
        return 2
