"""Provenance tracker.

Answers "would a merge pass right now" (`hotdocs verify`) through
`check_readiness`, and keeps the local, append-only history of
`hotdocs generate` attempts that component-gate-runner hands over through
`write_attempt_record`, read back by `last_requirement_failures`.
"""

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

VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] [--seed=<n>] "
    "[--rerun=<P-id>...] [--rerun-on-env-drift] [--repo-root=<dir>] [--format=json|text]"
)
TRACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"

_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)


# --------------------------------------------------------------------------
# Plain-value helpers
# --------------------------------------------------------------------------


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
            (k if isinstance(k, str) else str(k)): to_json(v) for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(
            (to_json(v) for v in value), key=lambda v: json.dumps(v, sort_keys=True)
        )
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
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


def _stored(value):
    """A dependency's result as stored in a report: its to_dict() when it has one."""
    to_dict = getattr(value, "to_dict", None)
    return to_dict() if callable(to_dict) else value


def _fields(result):
    """A result's fields as a fresh dict."""
    if isinstance(result, Mapping):
        return dict(result)
    return {k: v for k, v in vars(result).items() if not k.startswith("_")}


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _frontmatter(path):
    if not path.is_file():
        return {}
    match = _FRONTMATTER.match(path.read_text(encoding="utf-8"))
    return (yaml.safe_load(match.group(1)) or {}) if match else {}


def _corpus(root):
    """Every specs/components/*/component.md's frontmatter, keyed by its `id`."""
    corpus = {}
    for path in sorted((Path(root) / "specs" / "components").glob("*/component.md")):
        frontmatter = _frontmatter(path)
        corpus[frontmatter.get("id")] = frontmatter
    return corpus


def _changes(changes):
    items = list(changes or [])
    if not items:
        return "no details"
    if len(items) > 5:
        return "; ".join(items[:5]) + f"; and {len(items) - 5} more"
    return "; ".join(items)


def _failed_rids(report):
    results = _get(report, "requirement_results") or {}
    return sorted(rid for rid, verdict in results.items() if verdict == "fail")


def _failed_scenarios(scenarios):
    return ", ".join(_get(s, "id") for s in scenarios if _get(s, "result") == "fail")


def _no_scenarios(capability_id):
    return (
        f"{capability_id}: has no capability scenarios; "
        "add a CS- scenario to its file under specs/product/"
    )


# --------------------------------------------------------------------------
# Dependency loading
# --------------------------------------------------------------------------


def _tool_root():
    here = Path(__file__).resolve()
    return next((p.parent for p in here.parents if p.name == "gen"), here.parent)


def _load_dependency(repo_root, slug):
    name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{name}.py"
    if path.is_file():
        spec = importlib.util.spec_from_file_location(name, path)
    else:
        path = base / name / "__init__.py"
        spec = importlib.util.spec_from_file_location(
            name, path, submodule_search_locations=[str(path.parent)]
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class _Run:
    def __init__(self, repo_root, model, seed, llm_backend, rerun_on_env_drift):
        self.repo_root = repo_root
        self.root = Path(repo_root)
        self.model = model
        self.seed = seed
        self.llm_backend = llm_backend
        self.rerun_on_env_drift = rerun_on_env_drift
        self.loaded = {}
        self.components = {}
        self.capabilities = {}
        self.reasons = []
        self.notes_rerun = []
        self.notes_env = []
        self.predate_indirect = 0
        self.header_checked = 0

    def dep(self, slug):
        if slug not in self.loaded:
            self.loaded[slug] = _load_dependency(self.repo_root, slug)
        return self.loaded[slug]


# --------------------------------------------------------------------------
# Component checks
# --------------------------------------------------------------------------


def _manifest(root, slug):
    path = root / "gen" / slug / ".provenance.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _first_line(path):
    if not path.is_file():
        return None
    return (path.read_text(encoding="utf-8").splitlines() or [""])[0]


def _env_error(result):
    error = _get(result, "environment_error")
    return "unknown error" if error is None else error


def _walk(root, slug):
    """Depth-first walk of depends_on from `slug`: (dep slug, slugs between)."""
    seen = {slug}

    def visit(current, path):
        component_md = root / "specs" / "components" / current / "component.md"
        for dep_id in _frontmatter(component_md).get("depends_on") or []:
            dep = _slug(dep_id)
            if dep in seen:
                continue
            seen.add(dep)
            yield dep, path
            yield from visit(dep, path + [dep])

    return visit(slug, [])


def _cause(root, slug, current, recorded):
    if recorded is None:
        return "the record predates indirect dependency hashes"
    for dep, path in _walk(root, slug):
        if dep in current and recorded.get(dep) != current[dep]:
            return (
                f"{dep}, reached through {', '.join(path)}, "
                "changed its code since the record"
            )
    dep = sorted(
        s for s in set(current) | set(recorded) if current.get(s) != recorded.get(s)
    )[0]
    return f"{dep}, no longer reached, changed its code since the record"


def _testing_current(run, cid, slug, key, manifest):
    """R-TRACK-023: True when the component stays as the hit makes it."""
    recorded = manifest.get("testing_hash")
    if recorded is not None:
        if recorded == _get(key, "testing_hash"):
            return True
        run.reasons.append(
            f"{cid}: testing.md or a file on its Uses: line changed since the record "
            f"— hotdocs generate {cid} re-authors its stale tests"
        )
        return False
    if not (run.root / "specs" / "components" / slug / "testing.md").is_file():
        return True
    headers = run.dep("spec-bundle-assembler").criterion_headers(cid, run.repo_root)
    tests = run.root / "verification" / slug / "generated-test"
    stale = sorted(
        criterion
        for criterion, header in headers.items()
        if _first_line(tests / f"test_{criterion.lower().replace('-', '_')}.py") != header
    )
    if stale:
        run.reasons.append(
            f"{cid}: tests stale ({', '.join(stale)}) — hotdocs generate {cid} re-authors them"
        )
        return False
    run.header_checked += 1
    return True


def _indirect_current(run, cid, slug, key, manifest, result, env_unavailable):
    """R-TRACK-022 (and R-TRACK-024's case of it): True when ready."""
    current = _get(key, "indirect_code") or {}
    recorded = manifest.get("indirect_code")
    differs = bool(current) if recorded is None else recorded != current
    if not differs:
        return True
    cause = _cause(run.root, slug, current, recorded)
    if env_unavailable:
        run.reasons.append(
            f"{cid}: environment unavailable ({_env_error(result)}) — {cause}, "
            "and its tests can't run again here; "
            "run hotdocs verify again once the environment works"
        )
        return False
    report = run.dep("verifier-orchestrator").verify(cid, run.repo_root, mutate=False)
    run.components[cid] = {
        **_fields(result),
        "rerun": {"verification_report": _stored(report)},
    }
    criteria = list(_get(report, "criteria") or [])
    if _get(report, "overall") == "pass":
        skipped = sum(1 for c in criteria if _get(c, "result") == "skipped")
        if skipped:
            run.notes_rerun.append(
                f"{cid}: ready on a rerun of its committed tests; {skipped} criteria "
                "that need a model were not run (D437)"
            )
        if recorded is None:
            run.predate_indirect += 1
        return True
    failing = [c for c in criteria if _get(c, "result") == "fail"]
    count = len(failing)
    if failing and all(_get(c, "failure_origin") == "environment" for c in failing):
        message = _get(_get(failing[0], "failure_detail"), "message") or "unknown"
        entry = (
            f"{cid}: {count} tests fail in this environment ({message}) "
            "— fix the environment and run hotdocs verify again"
        )
    elif failing:
        entry = (
            f"{cid}: {count} tests fail; {cause} "
            f"— hotdocs generate --reverify-only {cid} settles it once they pass"
        )
    else:
        entry = (
            f"{cid}: interface drift found; {cause} "
            f"— hotdocs generate {cid} regenerates it"
        )
    run.reasons.append(entry)
    return False


def _judge_hit(run, cid, key, result, env_unavailable):
    report = _get(result, "verification_report")
    parts = []
    if _get(report, "overall") != "pass":
        failed = _failed_rids(report)
        parts.append(
            f"verification failed ({', '.join(failed)})" if failed else "verification failed"
        )
    if _get(_get(result, "license_scan"), "blocked"):
        parts.append("license_scan blocked")
    if parts:
        run.reasons.append(f"{cid}: " + "; ".join(parts))
        return
    slug = _slug(cid)
    manifest = _manifest(run.root, slug)
    if not _testing_current(run, cid, slug, key, manifest):
        return
    if not _indirect_current(run, cid, slug, key, manifest, result, env_unavailable):
        return
    if env_unavailable:
        run.notes_env.append(
            f"{cid}: ready, environment not rechecked here ({_env_error(result)})"
        )


def _rerun_component(run, cid, result):
    """R-TRACK-018: run the committed tests again here, recording nothing."""
    report = run.dep("verifier-orchestrator").verify(cid, run.repo_root)
    scan = run.dep("license-scanner").scan(cid, run.repo_root)
    run.components[cid] = {
        **_fields(result),
        "rerun": {"verification_report": _stored(report), "license_scan": _stored(scan)},
    }
    if _get(report, "overall") != "pass":
        failed = _failed_rids(report)
        what = "verification" + (f" ({', '.join(failed)})" if failed else "")
    elif _get(scan, "blocked") is True:
        what = "license_scan"
    else:
        return
    changes = _changes(_get(result, "environment_changes"))
    run.reasons.append(
        f"{cid}: environment differs ({changes}) — failed when run again here: {what}"
    )


def _check_component(run, cid):
    checker = run.dep("provenance-checker")
    if checker.current_sealed_key(cid, run.repo_root) is not None:
        result = checker.check_sealed_provenance(cid, run.repo_root)
        run.components[cid] = result
        if not _get(result, "hit"):
            run.reasons.append(
                f"{cid}: sealed provenance {_get(result, 'reason')} "
                f"— run hotdocs generate {cid}"
            )
        return
    try:
        key = checker.current_provenance_key(cid, run.repo_root)
    except Exception as exc:
        message = f"spec bundle unavailable: {exc}"
        run.components[cid] = {"hit": False, "reason": message}
        run.reasons.append(f"{cid}: {message}")
        return
    result = checker.check_provenance(
        cid,
        _get(key, "spec_bundle_hash"),
        _get(key, "gate_versions"),
        run.repo_root,
        _get(key, "spec_bundle_parts"),
    )
    run.components[cid] = result
    reason = _get(result, "reason")
    if _get(result, "hit") or reason == "environment unavailable":
        _judge_hit(run, cid, key, result, reason == "environment unavailable")
    elif reason == "environment differs" and run.rerun_on_env_drift:
        _rerun_component(run, cid, result)
    elif reason == "environment differs":
        changes = _changes(_get(result, "environment_changes"))
        run.reasons.append(
            f"{cid}: environment differs ({changes}) "
            f"— hotdocs generate {cid} re-verifies the committed code"
        )
    else:
        shown = "unknown reason" if reason is None else reason
        run.reasons.append(
            f"{cid}: no provenance for current spec state ({shown}) "
            f"— run hotdocs generate {cid}"
        )


# --------------------------------------------------------------------------
# Capability checks
# --------------------------------------------------------------------------


def _judge_capability(run, pid, result):
    run.capabilities[pid] = result
    report = _get(_get(result, "capability_scenario_report"), pid)
    if _get(report, "overall") == "pass":
        return
    scenarios = list(_get(report, "scenarios") or [])
    if not scenarios:
        run.reasons.append(_no_scenarios(pid))
        return
    run.reasons.append(f"{pid}: capability scenarios failed: {_failed_scenarios(scenarios)}")


def _check_capability(run, verifier, pid):
    result = verifier.check_capability_provenance(pid, run.repo_root)
    if _get(result, "hit"):
        _judge_capability(run, pid, result)
        return
    drift = _get(result, "reason") == "environment differs"
    changes = _changes(_get(result, "environment_changes"))
    if drift and run.rerun_on_env_drift:
        report = verifier.rerun_capability_scenarios(pid, run.repo_root)
        run.capabilities[pid] = {
            **_fields(result),
            "rerun": {"capability_scenario_report": _stored(report)},
        }
        entry = _get(report, pid)
        if _get(entry, "overall") == "pass":
            return
        scenarios = list(_get(entry, "scenarios") or [])
        if not scenarios:
            run.reasons.append(_no_scenarios(pid))
            return
        run.reasons.append(
            f"{pid}: environment differs ({changes}) "
            f"— scenarios failed when run again here: {_failed_scenarios(scenarios)}"
        )
        return
    if run.model is None:
        run.capabilities[pid] = result
        if drift:
            run.reasons.append(
                f"{pid}: environment differs ({changes}) — pass --model for a fresh run, "
                "or --rerun-on-env-drift to run its committed tests here"
            )
        else:
            run.reasons.append(f"{pid}: needs a fresh run; pass --model")
        return
    _judge_capability(
        run,
        pid,
        verifier.run_capability_gates(pid, run.repo_root, run.model, run.seed, run.llm_backend),
    )


def _scan_secrets(run):
    try:
        result = run.dep("secret-scanner").scan(run.repo_root)
    except Exception as exc:
        run.reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        return None
    if _get(result, "flagged"):
        matches = ", ".join(
            f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
            for m in _get(result, "matches") or []
        )
        run.reasons.append(f"secret_scan flagged: {matches}")
    return _stored(result)


# --------------------------------------------------------------------------
# Library
# --------------------------------------------------------------------------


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
    """Would a merge pass right now: one VerifyReport over the resolved scope."""
    run = _Run(repo_root, model, seed, llm_backend, rerun_on_env_drift)
    scope = "blast-radius" if changed_ids else "whole-corpus"
    corpus = _corpus(run.root)
    if changed_ids:
        radius = run.dep("impact-analyzer").compute_blast_radius(list(changed_ids), repo_root)
        error = _get(radius, "precondition_error")
        if error is not None:
            return {
                "scope": scope,
                "ready": False,
                "components": {},
                "capabilities": {},
                "secret_scan": None,
                "not_ready_reasons": [f"blast radius unavailable: {error}"],
                "notes": [],
            }
        component_ids = [_get(e, "component_id") for e in _get(radius, "impacted") or []]
    else:
        component_ids = list(corpus)

    for cid in component_ids:
        _check_component(run, cid)

    in_scope = set(component_ids)
    reruns = set(rerun or [])
    intersecting = {
        pid
        for cid, frontmatter in corpus.items()
        if cid in in_scope
        for pid in frontmatter.get("realizes") or []
    }
    capability_ids = sorted(intersecting | reruns)
    if capability_ids:
        verifier = run.dep("capability-scenario-verifier")
        for pid in capability_ids:
            if pid in reruns:
                _judge_capability(
                    run,
                    pid,
                    verifier.run_capability_gates(
                        pid, repo_root, model, seed, llm_backend, rerun=True
                    ),
                )
            else:
                _check_capability(run, verifier, pid)

    secret_scan = _scan_secrets(run) if component_ids else None

    notes = list(run.notes_rerun)
    if run.predate_indirect:
        notes.append(
            f"{run.predate_indirect} records predate indirect dependency hashes; "
            "hotdocs generate --reverify-only refreshes them without a model"
        )
    if run.header_checked:
        notes.append(
            f"{run.header_checked} records predate testing hashes; "
            "hotdocs generate --reverify-only refreshes them without a model, "
            "and verify is faster after that"
        )
    notes.extend(run.notes_env)
    return {
        "scope": scope,
        "ready": not run.reasons,
        "components": run.components,
        "capabilities": run.capabilities,
        "secret_scan": secret_scan,
        "not_ready_reasons": run.reasons,
        "notes": notes,
    }


def write_attempt_record(
    component_id, generation_result, verification_report, spec_bundle_hash, repo_root
):
    """Write one AttemptRecord, handed over by component-gate-runner, and return it."""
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
        handle.write(json.dumps(record, indent=2) + "\n")
    return record


def _feedback(verification):
    criteria = verification.get("criteria") or []
    failures = []
    for rid, verdict in (verification.get("requirement_results") or {}).items():
        if verdict != "fail":
            continue
        origins = [
            c.get("failure_origin") or "implementation"
            for c in criteria
            if c.get("covers") == rid and c.get("result") != "pass"
        ]
        if origins and all(o in ("test", "environment") for o in origins):
            continue
        failures.append(rid)
    return sorted(failures)


def last_requirement_failures(component_id, repo_root):
    """The failing R-ids of the most recent attempt that reached verification."""
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        verification = json.loads(path.read_text(encoding="utf-8")).get("verification")
        if verification is not None:
            return _feedback(verification)
    return []


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


class _UsageError(Exception):
    pass


_VERIFY_FLAGS = ("--changed", "--model", "--seed", "--rerun", "--repo-root", "--format")


def _usage_error(cause, usage):
    print(f"usage error: {cause}", file=sys.stderr)
    print(usage, file=sys.stderr)
    return 2


def _parse(args, value_flags, switches=()):
    values, positional, seen = {}, [], set()
    i = 0
    while i < len(args):
        arg = args[i]
        i += 1
        name, eq, value = arg.partition("=")
        if name in switches:
            if eq:
                raise _UsageError(f"{name} takes no value")
            seen.add(name)
            continue
        if name not in value_flags:
            if arg.startswith("-"):
                raise _UsageError(f"unknown argument: {arg}")
            positional.append(arg)
            continue
        if not eq:
            if i >= len(args) or args[i].startswith("--"):
                raise _UsageError(f"{name} needs a value")
            value = args[i]
            i += 1
        values.setdefault(name, []).append(value)
    return values, positional, seen


def _last(values, name, default):
    return values[name][-1] if name in values else default


def _main_verify(args):
    try:
        values, positional, seen = _parse(args, _VERIFY_FLAGS, ("--rerun-on-env-drift",))
        if positional:
            raise _UsageError(f"unknown argument: {positional[0]}")
        seed_text = _last(values, "--seed", "0")
        try:
            seed = int(seed_text)
        except ValueError:
            raise _UsageError(f"--seed must be an integer, not {seed_text!r}")
        fmt = _last(values, "--format", "text")
        if fmt not in ("json", "text"):
            raise _UsageError(f"invalid --format: {fmt!r}")
        model = _last(values, "--model", None)
        if model is not None and (not model.strip() or model.startswith("-")):
            raise _UsageError(f"--model needs a model id, not {model!r}")
        repo_root = Path(_last(values, "--repo-root", "."))
        reruns = values.get("--rerun", [])
        if reruns:
            if model is None:
                raise _UsageError("--rerun needs --model")
            realized = {
                pid
                for frontmatter in _corpus(repo_root).values()
                for pid in frontmatter.get("realizes") or []
            }
            for pid in reruns:
                if pid not in realized:
                    raise _UsageError(f"no component realizes {pid}")
    except _UsageError as exc:
        return _usage_error(str(exc), VERIFY_USAGE)

    kwargs = {"rerun_on_env_drift": "--rerun-on-env-drift" in seen}
    if reruns:
        kwargs["rerun"] = reruns
    report = check_readiness(repo_root, values.get("--changed") or None, model, seed, **kwargs)
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
        for note in _get(report, "notes") or []:
            print(f"note: {note}")
    return 0 if ready else 1


def _main_feedback(args):
    try:
        values, positional, _ = _parse(args, ("--repo-root",))
        if not positional:
            raise _UsageError("missing <component-id>")
        if len(positional) > 1:
            raise _UsageError(f"unknown argument: {positional[1]}")
    except _UsageError as exc:
        return _usage_error(str(exc), TRACK_USAGE)
    failures = last_requirement_failures(
        positional[0], Path(_last(values, "--repo-root", "."))
    )
    if failures:
        print(",".join(failures))
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["verify"]:
        return _main_verify(args[1:])
    if args[:2] == ["track", "feedback"]:
        return _main_feedback(args[2:])
    return _usage_error(
        f"unknown command: {' '.join(args[:2]) or '(none)'}",
        f"{VERIFY_USAGE}\n{TRACK_USAGE}",
    )
