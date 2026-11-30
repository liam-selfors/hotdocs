"""provenance-tracker: `hotdocs verify` readiness checks and AttemptRecord history."""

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


# ---------------------------------------------------------------------------
# Plain-value helpers
# ---------------------------------------------------------------------------


class _Record(dict):
    """A plain dict whose keys may also be read as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


class VerifyReport(_Record):
    pass


class AttemptRecord(_Record):
    pass


def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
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


# ---------------------------------------------------------------------------
# Dependency loading (R-TRACK-011)
# ---------------------------------------------------------------------------


def _dep_dir(repo_root, slug):
    d = Path(repo_root) / "gen" / slug
    if d.is_dir():
        return d
    for p in Path(__file__).resolve().parents:
        if p.name == "gen":
            return p / slug
    return d


def _load(repo_root, slug):
    name = slug.replace("-", "_")
    d = _dep_dir(repo_root, slug)
    flat = d / f"{name}.py"
    if flat.is_file():
        spec = importlib.util.spec_from_file_location(name, flat)
    else:
        spec = importlib.util.spec_from_file_location(
            name, d / name / "__init__.py",
            submodule_search_locations=[str(d / name)],
        )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Corpus reads
# ---------------------------------------------------------------------------


def _frontmatter(path):
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    block = []
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            block.append(line)
    return yaml.safe_load("\n".join(block)) or {}


def _component_frontmatters(repo_root):
    base = Path(repo_root) / "specs" / "components"
    return [_frontmatter(p) for p in sorted(base.glob("*/component.md"))]


# ---------------------------------------------------------------------------
# AttemptRecord (R-TRACK-004 / 007 / 008)
# ---------------------------------------------------------------------------


def write_attempt_record(component_id, generation_result, verification_report,
                         spec_bundle_hash, repo_root):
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
    out_dir = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{attempt_id}.json").write_text(
        json.dumps(record, indent=2), encoding="utf-8"
    )
    return record


def last_requirement_failures(component_id, repo_root):
    d = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(d.glob("*.json"), reverse=True):
        record = json.loads(path.read_text(encoding="utf-8"))
        verification = record.get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        failures = []
        for rid, result in (verification.get("requirement_results") or {}).items():
            if result != "fail":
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
# check_readiness (R-TRACK-009 / 010 / 011 / 012 / 016)
# ---------------------------------------------------------------------------


def _check_component(pc, cid, repo_root, reasons):
    sealed_key = pc.current_sealed_key(cid, repo_root)
    if sealed_key is not None:
        result = pc.check_sealed_provenance(cid, repo_root)
        if not _get(result, "hit"):
            reasons.append(
                f"{cid}: sealed provenance {_get(result, 'reason')} — "
                f"run hotdocs generate {cid}"
            )
        return result
    key = pc.current_provenance_key(cid, repo_root)
    result = pc.check_provenance(
        cid, _get(key, "spec_bundle_hash"), _get(key, "gate_versions"), repo_root
    )
    if not _get(result, "hit"):
        reasons.append(
            f"{cid}: no provenance for current spec state — "
            f"run hotdocs generate {cid}"
        )
        return result
    report = _get(result, "verification_report")
    if _get(report, "overall") != "pass":
        fails = [
            rid for rid, r in (_get(report, "requirement_results") or {}).items()
            if r == "fail"
        ]
        entry = f"{cid}: verification failed"
        if fails:
            entry += f": {', '.join(fails)}"
        reasons.append(entry)
    if _get(_get(result, "license_scan"), "blocked") is True:
        reasons.append(f"{cid}: license_scan blocked")
    return result


def _check_capability(csv, cap, repo_root, model, seed, llm_backend, reasons):
    result = csv.check_capability_provenance(cap, repo_root)
    if not _get(result, "hit"):
        if model is None:
            reasons.append(f"{cap}: needs a fresh run; pass --model")
            return result
        result = csv.run_capability_gates(cap, repo_root, model, seed, llm_backend)
    entry = _get(_get(result, "capability_scenario_report"), cap)
    if _get(entry, "overall") != "pass":
        scenarios = _get(entry, "scenarios") or []
        if not scenarios:
            reasons.append(
                f"{cap}: has no capability scenarios; add a CS- scenario to "
                f"its file under specs/product/"
            )
        else:
            failed = [
                _get(s, "id") for s in scenarios if _get(s, "result") == "fail"
            ]
            reasons.append(
                f"{cap}: capability scenarios failed: {', '.join(failed)}"
            )
    return result


def check_readiness(repo_root, changed_ids=None, model=None, seed=0,
                    llm_backend=None):
    components = {}
    capabilities = {}
    secret_scan = None
    reasons = []

    if changed_ids:
        scope = "blast-radius"
        ia = _load(repo_root, "impact-analyzer")
        radius = ia.compute_blast_radius(list(changed_ids), repo_root)
        error = _get(radius, "precondition_error")
        if error is not None:
            return VerifyReport(
                scope=scope,
                ready=False,
                components={},
                capabilities={},
                secret_scan=None,
                not_ready_reasons=[f"blast radius unavailable: {error}"],
            )
        ids = [_get(e, "component_id") for e in (_get(radius, "impacted") or [])]
        frontmatters = _component_frontmatters(repo_root)
    else:
        scope = "whole-corpus"
        frontmatters = _component_frontmatters(repo_root)
        ids = [fm.get("id") for fm in frontmatters]

    if ids:
        pc = _load(repo_root, "provenance-checker")
        for cid in ids:
            components[cid] = _check_component(pc, cid, repo_root, reasons)

        in_scope = set(ids)
        realized = {}
        for fm in frontmatters:
            for cap in fm.get("realizes") or []:
                realized.setdefault(cap, set()).add(fm.get("id"))
        caps = sorted(cap for cap, comps in realized.items() if comps & in_scope)
        if caps:
            csv = _load(repo_root, "capability-scenario-verifier")
            for cap in caps:
                capabilities[cap] = _check_capability(
                    csv, cap, repo_root, model, seed, llm_backend, reasons
                )

        try:
            ss = _load(repo_root, "secret-scanner")
            result = ss.scan(repo_root)
        except Exception as exc:
            reasons.append(
                f"secret_scan unavailable: {type(exc).__name__}: {exc}"
            )
        else:
            to_dict = getattr(result, "to_dict", None)
            secret_scan = to_dict() if callable(to_dict) else result
            if _get(result, "flagged"):
                matches = [
                    f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                    for m in (_get(result, "matches") or [])
                ]
                reasons.append(f"secret_scan flagged: {', '.join(matches)}")

    return VerifyReport(
        scope=scope,
        ready=not reasons,
        components=components,
        capabilities=capabilities,
        secret_scan=secret_scan,
        not_ready_reasons=reasons,
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

_VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text]"
)
_FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"


class _UsageError(Exception):
    pass


def _parse(tokens, value_flags, repeated=()):
    opts = {}
    positional = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        name, eq, value = token.partition("=")
        if name in value_flags:
            if not eq:
                if i + 1 >= len(tokens):
                    raise _UsageError(f"{name} requires a value")
                i += 1
                value = tokens[i]
            if name in repeated:
                opts.setdefault(name, []).append(value)
            else:
                opts[name] = value
        elif token.startswith("-"):
            raise _UsageError(f"unknown argument: {token}")
        else:
            positional.append(token)
        i += 1
    return opts, positional


def _usage(cause, usage_line):
    print(f"usage error: {cause}", file=sys.stderr)
    print(usage_line, file=sys.stderr)
    return 2


def _main_verify(tokens):
    try:
        opts, positional = _parse(
            tokens,
            ("--changed", "--model", "--seed", "--repo-root", "--format"),
            repeated=("--changed",),
        )
        if positional:
            raise _UsageError(f"unknown argument: {positional[0]}")
        try:
            seed = int(opts.get("--seed", "0"))
        except ValueError:
            raise _UsageError(f"--seed must be an integer: {opts['--seed']}")
        fmt = opts.get("--format", "text")
        if fmt not in ("json", "text"):
            raise _UsageError(f"invalid --format: {fmt}")
    except _UsageError as exc:
        return _usage(exc, _VERIFY_USAGE)
    report = check_readiness(
        Path(opts.get("--repo-root", ".")),
        opts.get("--changed") or None,
        opts.get("--model"),
        seed,
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report)))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _main_feedback(tokens):
    try:
        opts, positional = _parse(tokens, ("--repo-root",))
        if not positional:
            raise _UsageError("missing <component-id>")
        if len(positional) > 1:
            raise _UsageError(f"unknown argument: {positional[1]}")
    except _UsageError as exc:
        return _usage(exc, _FEEDBACK_USAGE)
    ids = last_requirement_failures(positional[0], Path(opts.get("--repo-root", ".")))
    if ids:
        print(",".join(ids))
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if argv[:1] == ["verify"]:
        return _main_verify(argv[1:])
    if argv[:2] == ["track", "feedback"]:
        return _main_feedback(argv[2:])
    return _usage(
        f"unknown command: {' '.join(argv[:2]) or '(none)'}",
        f"{_VERIFY_USAGE}\n{_FEEDBACK_USAGE}",
    )


if __name__ == "__main__":
    sys.exit(main())
