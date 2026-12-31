"""Provenance tracker: ``hotdocs verify`` readiness checks and attempt records.

``check_readiness`` answers "would a merge pass right now" over a blast
radius or the whole corpus.  ``write_attempt_record`` is called directly by
component-gate-runner with plain values (never one of that component's own
types), and ``last_requirement_failures`` reads those records back.
"""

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

USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] [--seed=<n>] "
    "[--rerun=<P-id>...] [--rerun-on-env-drift] [--repo-root=<dir>] [--format=json|text]\n"
    "       hotdocs track feedback <component-id> [--repo-root=<dir>]"
)


# ---------------------------------------------------------------------------
# Value helpers
# ---------------------------------------------------------------------------

def _get(obj, key, default=None):
    """Dual dict-or-attribute access."""
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def to_json(value):
    """Convert ``value`` to plain JSON values (specs/architecture/json-values.md)."""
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
            (to_json(v) for v in value),
            key=lambda item: json.dumps(item, sort_keys=True),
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


def _fields(obj):
    """A plain dict of a result's own fields."""
    if isinstance(obj, Mapping):
        return dict(obj)
    if dataclasses.is_dataclass(obj):
        return {f.name: getattr(obj, f.name) for f in dataclasses.fields(obj)}
    return {k: v for k, v in vars(obj).items() if not k.startswith("_")}


def _stored(report):
    """A report as stored: its ``to_dict()`` when it has one, else itself."""
    to_dict = getattr(report, "to_dict", None)
    if callable(to_dict):
        return to_dict()
    return report


def _failing_rids(report):
    results = _get(report, "requirement_results") or {}
    return sorted(rid for rid, val in results.items() if val == "fail")


def _changes(result):
    changes = list(_get(result, "environment_changes") or [])
    if not changes:
        return "no details"
    if len(changes) > 5:
        return "; ".join(changes[:5]) + f"; and {len(changes) - 5} more"
    return "; ".join(changes)


# ---------------------------------------------------------------------------
# Dependency loading
# ---------------------------------------------------------------------------

def _tool_root():
    here = Path(__file__).resolve()
    return next(parent.parent for parent in here.parents if parent.name == "gen")


def _load_dependency(slug, repo_root):
    module_name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module_name}.py"
    locations = None
    if not path.is_file():
        path = base / module_name / "__init__.py"
        locations = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module_name, str(path), submodule_search_locations=locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Corpus reads
# ---------------------------------------------------------------------------

def _frontmatter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            data = yaml.safe_load("\n".join(lines[1:i]))
            return data if isinstance(data, dict) else {}
    return {}


def _component_index(root):
    """Frontmatter of every specs/components/*/component.md, keyed by its id."""
    index = {}
    for path in sorted((Path(root) / "specs" / "components").glob("*/component.md")):
        fm = _frontmatter(path)
        if fm.get("id"):
            index[fm["id"]] = fm
    return index


def _manifest(root, slug):
    path = Path(root) / "gen" / slug / ".provenance.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _indirect_cause(cid, man_ic, key_ic, index):
    if man_ic is None:
        return "the record predates indirect dependency hashes"
    visited = {cid.removeprefix("comp-")}

    def walk(node_id, path):
        for dep_id in (index.get(node_id) or {}).get("depends_on") or []:
            slug = str(dep_id).removeprefix("comp-")
            if slug in visited:
                continue
            visited.add(slug)
            if slug in key_ic and man_ic.get(slug) != key_ic[slug]:
                return slug, path
            found = walk("comp-" + slug, path + [slug])
            if found:
                return found
        return None

    found = walk(cid, [])
    if found:
        dep, path = found
        return f"{dep}, reached through {', '.join(path)}, changed its code since the record"
    differing = {
        s for s in set(key_ic) | set(man_ic) if key_ic.get(s) != man_ic.get(s)
    }
    dep = (sorted(s for s in differing if s not in key_ic) or sorted(differing))[0]
    return f"{dep}, no longer reached, changed its code since the record"


# ---------------------------------------------------------------------------
# check_readiness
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
    """Would a merge pass right now (R-TRACK-009/010/016)."""
    root = Path(repo_root)
    loaded = {}

    def dep(slug):
        if slug not in loaded:
            loaded[slug] = _load_dependency(slug, repo_root)
        return loaded[slug]

    scope = "blast-radius" if changed_ids else "whole-corpus"
    components = {}
    capabilities = {}
    reasons = []
    notes22 = []
    notes24 = []
    predate_indirect = 0
    predate_testing = 0

    index = _component_index(root)

    if changed_ids:
        report = dep("impact-analyzer").compute_blast_radius(changed_ids, repo_root)
        error = _get(report, "precondition_error")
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
        component_ids = [
            _get(entry, "component_id") for entry in _get(report, "impacted") or []
        ]
    else:
        component_ids = list(index)

    # -- components ---------------------------------------------------------
    for cid in component_ids:
        checker = dep("provenance-checker")
        slug = cid.removeprefix("comp-")

        if checker.current_sealed_key(cid, repo_root) is not None:
            result = checker.check_sealed_provenance(cid, repo_root)
            components[cid] = result
            if not _get(result, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(result, 'reason')} "
                    f"{DASH} run hotdocs generate {cid}"
                )
            continue

        try:
            key = checker.current_provenance_key(cid, repo_root)
        except Exception as exc:
            components[cid] = {"hit": False, "reason": f"spec bundle unavailable: {exc}"}
            reasons.append(f"{cid}: spec bundle unavailable: {exc}")
            continue

        result = checker.check_provenance(
            cid,
            _get(key, "spec_bundle_hash"),
            _get(key, "gate_versions"),
            repo_root,
            _get(key, "spec_bundle_parts"),
        )
        components[cid] = result
        reason = _get(result, "reason")
        env_unavailable = reason == "environment unavailable"

        if not _get(result, "hit") and not env_unavailable:
            if reason == "environment differs":
                changes = _changes(result)
                if rerun_on_env_drift:
                    report = dep("verifier-orchestrator").verify(cid, repo_root)
                    scan = dep("license-scanner").scan(cid, repo_root)
                    components[cid] = {
                        **_fields(result),
                        "rerun": {
                            "verification_report": _stored(report),
                            "license_scan": _stored(scan),
                        },
                    }
                    if _get(report, "overall") != "pass":
                        ids = _failing_rids(report)
                        what = "verification" + (f" ({', '.join(ids)})" if ids else "")
                        reasons.append(
                            f"{cid}: environment differs ({changes}) {DASH} "
                            f"failed when run again here: {what}"
                        )
                    elif _get(scan, "blocked") is True:
                        reasons.append(
                            f"{cid}: environment differs ({changes}) {DASH} "
                            f"failed when run again here: license_scan"
                        )
                else:
                    reasons.append(
                        f"{cid}: environment differs ({changes}) {DASH} "
                        f"hotdocs generate {cid} re-verifies the committed code"
                    )
            else:
                shown = "unknown reason" if reason is None else reason
                reasons.append(
                    f"{cid}: no provenance for current spec state ({shown}) "
                    f"{DASH} run hotdocs generate {cid}"
                )
            continue

        # A hit, or an `environment unavailable` miss judged as a hit (R-TRACK-024).
        verification = _get(result, "verification_report")
        failed = []
        if _get(verification, "overall") != "pass":
            ids = _failing_rids(verification)
            failed.append("verification failed" + (f" ({', '.join(ids)})" if ids else ""))
        if _get(_get(result, "license_scan"), "blocked") is True:
            failed.append("license_scan blocked")
        if failed:
            reasons.append(f"{cid}: " + "; ".join(failed))
            continue

        manifest = _manifest(root, slug)

        # R-TRACK-023: testing hash.
        man_th = manifest.get("testing_hash")
        if man_th is not None:
            if man_th != _get(key, "testing_hash"):
                reasons.append(
                    f"{cid}: testing.md or a file on its Uses: line changed since the record "
                    f"{DASH} hotdocs generate {cid} re-authors its stale tests"
                )
                continue
        elif (root / "specs" / "components" / slug / "testing.md").is_file():
            headers = dep("spec-bundle-assembler").criterion_headers(cid, repo_root)
            stale = []
            for crit_id, header in headers.items():
                name = "test_" + crit_id.lower().replace("-", "_") + ".py"
                path = root / "verification" / slug / "generated-test" / name
                if (
                    not path.is_file()
                    or path.read_text(encoding="utf-8").split("\n", 1)[0] != header
                ):
                    stale.append(crit_id)
            if stale:
                reasons.append(
                    f"{cid}: tests stale ({', '.join(sorted(stale))}) "
                    f"{DASH} hotdocs generate {cid} re-authors them"
                )
                continue
            predate_testing += 1

        # R-TRACK-022: indirect dependency code.
        man_ic = manifest.get("indirect_code")
        key_ic = _get(key, "indirect_code") or {}
        differs = bool(key_ic) if man_ic is None else man_ic != key_ic
        error = _get(result, "environment_error")
        error_text = "unknown error" if error is None else error

        if differs:
            cause = _indirect_cause(cid, man_ic, key_ic, index)
            if env_unavailable:
                reasons.append(
                    f"{cid}: environment unavailable ({error_text}) {DASH} {cause}, "
                    f"and its tests can't run again here; run hotdocs verify again "
                    f"once the environment works"
                )
                continue
            report = dep("verifier-orchestrator").verify(cid, repo_root, mutate=False)
            components[cid] = {
                **_fields(result),
                "rerun": {"verification_report": _stored(report)},
            }
            criteria = _get(report, "criteria") or []
            if _get(report, "overall") == "pass":
                skipped = sum(1 for c in criteria if _get(c, "result") == "skipped")
                if skipped:
                    notes22.append(
                        f"{cid}: ready on a rerun of its committed tests; {skipped} "
                        f"criteria that need a model were not run (D437)"
                    )
                if man_ic is None:
                    predate_indirect += 1
                continue
            fails = [c for c in criteria if _get(c, "result") == "fail"]
            if fails and all(_get(c, "failure_origin") == "environment" for c in fails):
                message = _get(_get(fails[0], "failure_detail"), "message")
                message = "unknown" if message is None else message
                reasons.append(
                    f"{cid}: {len(fails)} tests fail in this environment ({message}) "
                    f"{DASH} fix the environment and run hotdocs verify again"
                )
            elif fails:
                reasons.append(
                    f"{cid}: {len(fails)} tests fail; {cause} {DASH} "
                    f"hotdocs generate --reverify-only {cid} settles it once they pass"
                )
            else:
                reasons.append(
                    f"{cid}: interface drift found; {cause} {DASH} "
                    f"hotdocs generate {cid} regenerates it"
                )
            continue

        if env_unavailable:
            notes24.append(f"{cid}: ready, environment not rechecked here ({error_text})")

    # -- capabilities ---------------------------------------------------------
    in_scope = set(component_ids)
    intersecting = {
        pid
        for comp_id, fm in index.items()
        if comp_id in in_scope
        for pid in fm.get("realizes") or []
    }
    rerun_ids = set(rerun or [])

    def judge(pid, result):
        entry = _get(_get(result, "capability_scenario_report"), pid)
        if _get(entry, "overall") != "pass":
            scenarios = _get(entry, "scenarios") or []
            if not scenarios:
                reasons.append(
                    f"{pid}: has no capability scenarios; add a CS- scenario to its "
                    f"file under specs/product/"
                )
            else:
                ids = [_get(s, "id") for s in scenarios if _get(s, "result") == "fail"]
                reasons.append(f"{pid}: capability scenarios failed: {', '.join(ids)}")

    for pid in sorted(intersecting | rerun_ids):
        verifier = dep("capability-scenario-verifier")
        if pid in rerun_ids:
            result = verifier.run_capability_gates(
                pid, repo_root, model, seed, llm_backend, rerun=True
            )
            capabilities[pid] = result
            judge(pid, result)
            continue
        result = verifier.check_capability_provenance(pid, repo_root)
        reason = _get(result, "reason")
        if _get(result, "hit"):
            capabilities[pid] = result
            judge(pid, result)
        elif reason == "environment differs" and rerun_on_env_drift:
            report = verifier.rerun_capability_scenarios(pid, repo_root)
            capabilities[pid] = {
                **_fields(result),
                "rerun": {"capability_scenario_report": report},
            }
            entry = _get(report, pid)
            if _get(entry, "overall") != "pass":
                scenarios = _get(entry, "scenarios") or []
                if not scenarios:
                    reasons.append(
                        f"{pid}: has no capability scenarios; add a CS- scenario to its "
                        f"file under specs/product/"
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
                    f"{pid}: environment differs ({_changes(result)}) {DASH} pass --model "
                    f"for a fresh run, or --rerun-on-env-drift to run its committed tests here"
                )
            else:
                reasons.append(f"{pid}: needs a fresh run; pass --model")
        else:
            result = verifier.run_capability_gates(pid, repo_root, model, seed, llm_backend)
            capabilities[pid] = result
            judge(pid, result)

    # -- repository secret scan (R-TRACK-016) ---------------------------------
    secret_scan = None
    if component_ids:
        try:
            scan_result = dep("secret-scanner").scan(repo_root)
        except Exception as exc:
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            secret_scan = _stored(scan_result)
            if _get(scan_result, "flagged"):
                matches = _get(scan_result, "matches") or []
                reasons.append(
                    "secret_scan flagged: "
                    + ", ".join(
                        f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                        for m in matches
                    )
                )

    notes = list(notes22)
    if predate_indirect:
        notes.append(
            f"{predate_indirect} records predate indirect dependency hashes; hotdocs generate "
            f"--reverify-only --all-stale refreshes them without a model"
        )
    if predate_testing:
        notes.append(
            f"{predate_testing} records predate testing hashes; hotdocs generate "
            f"--reverify-only --all-stale refreshes them without a model, and verify is "
            f"faster after that"
        )
    notes.extend(notes24)

    return {
        "scope": scope,
        "ready": not reasons,
        "components": components,
        "capabilities": capabilities,
        "secret_scan": secret_scan,
        "not_ready_reasons": reasons,
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# Attempt records
# ---------------------------------------------------------------------------

def write_attempt_record(
    component_id,
    generation_result,
    verification_report,
    spec_bundle_hash,
    repo_root,
):
    """Write one AttemptRecord under .hotdocs/attempts/<component_id>/ and return it.

    The inputs are plain values handed over by component-gate-runner; they
    are converted to JSON values, and the returned record holds exactly the
    converted form written to disk.
    """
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
        handle.write(json.dumps(record, indent=2, ensure_ascii=False))
    return record


def last_requirement_failures(component_id, repo_root):
    """Failing R-ids of the most recent attempt with a non-null verification."""
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    for path in sorted(directory.glob("*.json"), reverse=True):
        record = json.loads(path.read_text(encoding="utf-8"))
        verification = record.get("verification")
        if verification is None:
            continue
        criteria = verification.get("criteria") or []
        failures = []
        for rid, value in (verification.get("requirement_results") or {}).items():
            if value != "fail":
                continue
            covering = [
                c for c in criteria
                if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if covering and all(
                c.get("failure_origin") in ("test", "environment") for c in covering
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


_REPEATED = {"--changed", "--rerun"}


def _parse(args, value_flags, bool_flags):
    opts = {}
    positional = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg.startswith("--"):
            name, eq, value = arg.partition("=")
            if name in bool_flags:
                if eq:
                    raise _UsageError(f"{name} takes no value")
                opts[name] = True
            elif name in value_flags:
                if not eq:
                    if i + 1 >= len(args) or args[i + 1].startswith("--"):
                        raise _UsageError(f"{name} needs a value")
                    i += 1
                    value = args[i]
                if name in _REPEATED:
                    opts.setdefault(name, []).append(value)
                else:
                    opts[name] = value
            else:
                raise _UsageError(f"unknown argument: {arg}")
        else:
            positional.append(arg)
        i += 1
    return opts, positional


def _main_verify(args):
    opts, positional = _parse(
        args,
        {"--changed", "--model", "--seed", "--rerun", "--repo-root", "--format"},
        {"--rerun-on-env-drift"},
    )
    if positional:
        raise _UsageError(f"unknown argument: {positional[0]}")
    model = opts.get("--model")
    if model is not None and (not model.strip() or model.startswith("-")):
        raise _UsageError(f"--model needs a model id, not {model!r}")
    try:
        seed = int(opts.get("--seed", "0"))
    except ValueError:
        raise _UsageError(f"--seed must be an integer, not {opts['--seed']!r}") from None
    fmt = opts.get("--format", "text")
    if fmt not in ("json", "text"):
        raise _UsageError(f"--format must be json or text, not {fmt!r}")
    repo_root = Path(opts.get("--repo-root", "."))
    rerun = opts.get("--rerun")
    if rerun:
        if model is None:
            raise _UsageError("--rerun needs --model")
        realized = {
            pid
            for fm in _component_index(repo_root).values()
            for pid in fm.get("realizes") or []
        }
        for pid in rerun:
            if pid not in realized:
                raise _UsageError(f"no component realizes {pid}")

    kwargs = {"rerun_on_env_drift": "--rerun-on-env-drift" in opts}
    if rerun:
        kwargs["rerun"] = rerun
    result = check_readiness(repo_root, opts.get("--changed"), model, seed, **kwargs)

    ready = bool(_get(result, "ready"))
    if fmt == "json":
        print(json.dumps(to_json(result), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(result, "not_ready_reasons") or []:
            print(reason)
        for note in _get(result, "notes") or []:
            print(f"note: {note}")
    return 0 if ready else 1


def _main_feedback(args):
    opts, positional = _parse(args, {"--repo-root"}, set())
    if not positional:
        raise _UsageError("missing <component-id>")
    if len(positional) > 1:
        raise _UsageError(f"unknown argument: {positional[1]}")
    failures = last_requirement_failures(
        positional[0], Path(opts.get("--repo-root", "."))
    )
    if failures:
        print(",".join(failures))
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args[:1] == ["verify"]:
            return _main_verify(args[1:])
        if args[:2] == ["track", "feedback"]:
            return _main_feedback(args[2:])
        raise _UsageError("expected 'verify' or 'track feedback'")
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
