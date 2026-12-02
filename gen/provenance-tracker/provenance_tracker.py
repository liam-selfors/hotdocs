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

VERIFY_USAGE = (
    "usage: hotdocs verify [--changed=<spec-id>...] [--model=<model-id>] "
    "[--seed=<n>] [--repo-root=<dir>] [--format=json|text]"
)
FEEDBACK_USAGE = "usage: hotdocs track feedback <component-id> [--repo-root=<dir>]"
TOP_USAGE = (
    "usage: hotdocs verify [options] | hotdocs track feedback <component-id> "
    "[--repo-root=<dir>]"
)


class _Record(dict):
    """A plain dict whose keys are also readable as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


class VerifyReport(_Record):
    pass


class AttemptRecord(_Record):
    pass


# ---------------------------------------------------------------------------
# Helpers


def _get(obj, name, default=None):
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _to_json(value):
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else repr(value)
    if isinstance(value, Mapping):
        return {
            (k if isinstance(k, str) else str(k)): _to_json(v)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_to_json(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted(
            (_to_json(v) for v in value),
            key=lambda item: json.dumps(item, sort_keys=True),
        )
    if isinstance(value, (bytes, bytearray)):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, enum.Enum):
        return _to_json(value.value)
    if callable(getattr(value, "to_dict", None)):
        return _to_json(value.to_dict())
    if dataclasses.is_dataclass(value):
        return {
            f.name: _to_json(getattr(value, f.name))
            for f in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {
            k: _to_json(v)
            for k, v in vars(value).items()
            if not k.startswith("_") and not callable(v)
        }
    return repr(value)


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(slug: str, repo_root):
    module_name = slug.replace("-", "_")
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


def _corpus(repo_root):
    """Every component.md's (id, realizes) pair, by directory name order."""
    entries = []
    for path in sorted((Path(repo_root) / "specs" / "components").glob("*/component.md")):
        fm = yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1]) or {}
        realizes = fm.get("realizes") or []
        if isinstance(realizes, str):
            realizes = [realizes]
        entries.append((fm.get("id"), list(realizes)))
    return entries


# ---------------------------------------------------------------------------
# check_readiness


def check_readiness(
    repo_root: Path,
    changed_ids: list[str] | None = None,
    model: str | None = None,
    seed: int = 0,
    llm_backend=None,
) -> VerifyReport:
    components: dict = {}
    capabilities: dict = {}
    reasons: list[str] = []
    secret_scan = None

    corpus = _corpus(repo_root)

    if changed_ids:
        scope = "blast-radius"
        impact = _load("impact-analyzer", repo_root)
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
        component_ids = [_get(e, "component_id") for e in (_get(blast, "impacted") or [])]
    else:
        scope = "whole-corpus"
        component_ids = [cid for cid, _ in corpus]

    if component_ids:
        checker = _load("provenance-checker", repo_root)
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
                reasons.append(
                    f"{cid}: no provenance for current spec state — run hotdocs generate {cid}"
                )
                continue
            report = _get(result, "verification_report")
            if _get(report, "overall") != "pass":
                rr = _get(report, "requirement_results") or {}
                failed = [rid for rid, verdict in rr.items() if verdict == "fail"]
                reasons.append(
                    f"{cid}: verification failed"
                    + (f": {', '.join(failed)}" if failed else "")
                )
            if _get(_get(result, "license_scan"), "blocked"):
                reasons.append(f"{cid}: license_scan blocked")
        else:
            result = checker.check_sealed_provenance(cid, repo_root)
            components[cid] = result
            if not _get(result, "hit"):
                reasons.append(
                    f"{cid}: sealed provenance {_get(result, 'reason')} — run hotdocs generate {cid}"
                )

    scope_set = set(component_ids)
    caps: set = set()
    for cid, realizes in corpus:
        if cid in scope_set:
            caps.update(realizes)

    if caps:
        verifier = _load("capability-scenario-verifier", repo_root)
    for cap in sorted(caps):
        result = verifier.check_capability_provenance(cap, repo_root)
        if not _get(result, "hit"):
            if model is None:
                capabilities[cap] = result
                reasons.append(f"{cap}: needs a fresh run; pass --model")
                continue
            result = verifier.run_capability_gates(cap, repo_root, model, seed, llm_backend)
        capabilities[cap] = result
        cap_report = _get(_get(result, "capability_scenario_report"), cap)
        if _get(cap_report, "overall") != "pass":
            scenarios = _get(cap_report, "scenarios") or []
            if not scenarios:
                reasons.append(
                    f"{cap}: has no capability scenarios; add a CS- scenario to its file under specs/product/"
                )
            else:
                ids = [_get(s, "id") for s in scenarios if _get(s, "result") == "fail"]
                reasons.append(f"{cap}: capability scenarios failed: {', '.join(ids)}")

    if component_ids:
        try:
            scanner = _load("secret-scanner", repo_root)
            scanned = scanner.scan(repo_root)
        except Exception as exc:  # noqa: BLE001 - reported, never raised
            reasons.append(f"secret_scan unavailable: {type(exc).__name__}: {exc}")
        else:
            to_dict = getattr(scanned, "to_dict", None)
            secret_scan = to_dict() if callable(to_dict) else scanned
            if _get(scanned, "flagged"):
                matches = _get(scanned, "matches") or []
                reasons.append(
                    "secret_scan flagged: "
                    + ", ".join(
                        f"{_get(m, 'file')}:{_get(m, 'line')} {_get(m, 'rule_id')}"
                        for m in matches
                    )
                )

    return VerifyReport(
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
) -> AttemptRecord:
    now = datetime.now(timezone.utc)
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    attempt_id = f"{timestamp}-{now.microsecond:06x}"
    record = AttemptRecord(
        attempt_id=attempt_id,
        component_id=component_id,
        timestamp=timestamp,
        spec_bundle_hash=spec_bundle_hash,
        generation=_to_json(generation_result),
        verification=_to_json(verification_report),
    )
    directory = Path(repo_root) / ".hotdocs" / "attempts" / component_id
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / f"{attempt_id}.json", "x", encoding="utf-8") as fh:
        fh.write(json.dumps(record, indent=2))
    return record


def last_requirement_failures(component_id: str, repo_root: Path) -> list[str]:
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
            not_passing = [
                c for c in criteria if c.get("covers") == rid and c.get("result") != "pass"
            ]
            if not_passing and all(
                c.get("failure_origin", "implementation") in ("test", "environment")
                for c in not_passing
            ):
                continue
            failures.append(rid)
        return failures
    return []


# ---------------------------------------------------------------------------
# CLI


class _UsageError(Exception):
    pass


def _parse(args, value_flags):
    opts: dict = {}
    positionals: list = []
    i = 0
    while i < len(args):
        token = args[i]
        name, eq, value = token.partition("=")
        if name in value_flags:
            if not eq:
                if i + 1 >= len(args):
                    raise _UsageError(f"{name} requires a value")
                i += 1
                value = args[i]
            opts.setdefault(name, []).append(value)
        elif token.startswith("-"):
            raise _UsageError(f"unknown argument: {token}")
        else:
            positionals.append(token)
        i += 1
    return opts, positionals


def _usage(cause: str, usage: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(usage, file=sys.stderr)
    return 2


def _main_verify(args) -> int:
    try:
        opts, positionals = _parse(
            args, {"--changed", "--model", "--seed", "--repo-root", "--format"}
        )
        if positionals:
            raise _UsageError(f"unknown argument: {positionals[0]}")
        seed_text = opts.get("--seed", ["0"])[-1]
        try:
            seed = int(seed_text)
        except ValueError:
            raise _UsageError(f"--seed must be an integer: {seed_text}") from None
        fmt = opts.get("--format", ["text"])[-1]
        if fmt not in ("json", "text"):
            raise _UsageError(f"invalid --format: {fmt}")
    except _UsageError as exc:
        return _usage(str(exc), VERIFY_USAGE)
    repo_root = Path(opts["--repo-root"][-1]) if "--repo-root" in opts else Path.cwd()
    model = opts.get("--model", [None])[-1]
    report = check_readiness(
        repo_root,
        changed_ids=opts.get("--changed") or None,
        model=model,
        seed=seed,
    )
    ready = bool(_get(report, "ready"))
    if fmt == "json":
        print(json.dumps(_to_json(report), indent=2))
    else:
        print("ready" if ready else "not ready")
        for reason in _get(report, "not_ready_reasons") or []:
            print(reason)
    return 0 if ready else 1


def _main_feedback(args) -> int:
    try:
        opts, positionals = _parse(args, {"--repo-root"})
        if not positionals:
            raise _UsageError("missing <component-id>")
        if len(positionals) > 1:
            raise _UsageError(f"unknown argument: {positionals[1]}")
    except _UsageError as exc:
        return _usage(str(exc), FEEDBACK_USAGE)
    repo_root = Path(opts["--repo-root"][-1]) if "--repo-root" in opts else Path.cwd()
    failures = last_requirement_failures(positionals[0], repo_root)
    if failures:
        print(",".join(failures))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["verify"]:
        return _main_verify(args[1:])
    if args[:2] == ["track", "feedback"]:
        return _main_feedback(args[2:])
    return _usage("expected 'verify' or 'track feedback'", TOP_USAGE)
