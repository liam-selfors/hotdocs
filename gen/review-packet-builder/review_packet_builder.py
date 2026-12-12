"""Review Packet Builder: assembles the human-readable summary a reviewer
reads before merging -- spec diff, changed requirements, regenerated
components, verification results, compliance flags, provenance-hit status,
capability scenarios, exemption changes, screenshots and residual risk --
never the generated code itself.

Every verification/scan/capability field is read from provenance-tracker's
own ``check_readiness`` (R-PACKET-011, D90).
"""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"

USAGE = (
    "usage: hotdocs review-packet build --changed=<spec-id>... "
    "[--repo-root=<dir>] [--format=markdown|json]"
)

SCREENSHOT_NOTE = (
    "Screenshots are local files under .hotdocs/ (not committed); "
    "attach them to the PR to show them there."
)

_R_ID = re.compile(r"R-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d+")
_COMPONENT_MD = re.compile(r"specs/components/([^/]+)/component\.md")
_OVERRIDES = re.compile(r"gen/([^/]+)/\.overrides\.json")


# ---------------------------------------------------------------------------
# Dependency loading (R-PACKET-013)
# ---------------------------------------------------------------------------

def _tool_root() -> Path:
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _load_provenance_tracker(repo_root: Path):
    directory = Path(repo_root) / "gen" / "provenance-tracker"
    if not directory.is_dir():
        directory = _tool_root() / "gen" / "provenance-tracker"
    spec = importlib.util.spec_from_file_location(
        "provenance_tracker", directory / "provenance_tracker.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["provenance_tracker"] = module
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Value helpers
# ---------------------------------------------------------------------------

def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _to_json(value):
    if isinstance(value, dict):
        return {str(k): _to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json(v) for v in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: _to_json(getattr(value, f.name))
            for f in dataclasses.fields(value)
        }
    if hasattr(value, "__dict__"):
        return {str(k): _to_json(v) for k, v in vars(value).items()}
    return value


def _slug(component_id: str) -> str:
    return component_id.removeprefix("comp-")


# ---------------------------------------------------------------------------
# Git (R-PACKET-001, R-PACKET-007, R-PACKET-009)
# ---------------------------------------------------------------------------

def _git(repo_root: Path, *args: str):
    """Run git in repo_root; None on any failure (R-PACKET-009)."""
    root = Path(repo_root).resolve()
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(root.parent))
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            env=env,
            check=False,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace")


def _default_branch(repo_root: Path):
    ref = _git(repo_root, "symbolic-ref", "--quiet", "--short",
               "refs/remotes/origin/HEAD")
    if ref and ref.strip():
        return ref.strip()
    for name in ("main", "master"):
        if _git(repo_root, "rev-parse", "--verify", "--quiet",
                name + "^{commit}") is not None:
            return name
    return None


def _diff_base(repo_root: Path) -> str:
    head = (_git(repo_root, "rev-parse", "--verify", "HEAD") or "").strip()
    default = _default_branch(repo_root)
    if default is None:
        return EMPTY_TREE
    merge_base = (_git(repo_root, "merge-base", "HEAD", default) or "").strip()
    if merge_base and merge_base != head:
        return merge_base
    return EMPTY_TREE


def _spec_diff(repo_root: Path, base: str) -> str:
    return _git(repo_root, "diff", "--no-color", "--no-ext-diff",
                "--no-renames", base, "HEAD", "--", "specs/") or ""


def _is_sealed(text) -> bool:
    if not text:
        return False
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        if key == "sealed":
            value = value.split("#", 1)[0].strip().strip("'\"").lower()
            return value == "true"
    return False


def _exemption_changes(repo_root: Path, base: str) -> dict:
    listing = _git(repo_root, "diff", "--name-only", "-z", "--no-renames",
                   base, "HEAD") or ""
    paths = sorted({p for p in listing.split("\0") if p})
    sealed = set()
    overrides = set()
    for path in paths:
        match = _COMPONENT_MD.fullmatch(path)
        if match:
            if not _is_sealed(_git(repo_root, "show", f"HEAD:{path}")):
                continue
            log = _git(repo_root, "log", "--follow", "--format=%H",
                       "HEAD", "--", path) or ""
            commits = log.split()
            first_sealed = bool(commits) and _is_sealed(
                _git(repo_root, "show", f"{commits[-1]}:{path}")
            )
            if not first_sealed:
                sealed.add("comp-" + match.group(1))
            continue
        match = _OVERRIDES.fullmatch(path)
        if match:
            at_head = _git(repo_root, "cat-file", "-e", f"HEAD:{path}") is not None
            at_base = _git(repo_root, "cat-file", "-e", f"{base}:{path}") is not None
            if at_head and not at_base:
                overrides.add("comp-" + match.group(1))
    return {"sealed": sorted(sealed), "pinned_overrides": sorted(overrides)}


# ---------------------------------------------------------------------------
# Screenshots (R-PACKET-014)
# ---------------------------------------------------------------------------

def _screenshots(repo_root: Path, component_ids: list) -> dict:
    root = Path(repo_root)
    result = {}
    for component_id in component_ids:
        directory = root / ".hotdocs" / "screenshots" / _slug(component_id)
        result[component_id] = sorted(
            p.relative_to(root).as_posix() for p in directory.rglob("*.png")
        )
    return result


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------

def build_review_packet(changed_ids: list, repo_root: Path) -> dict:
    repo_root = Path(repo_root)
    tracker = _load_provenance_tracker(repo_root)
    report = tracker.check_readiness(repo_root, list(changed_ids))

    components = _get(report, "components") or {}
    capabilities = _get(report, "capabilities") or {}
    regenerated = list(components)

    verification_results = {}
    license_flags = []
    hit_status = {}
    residual_risk = []
    for component_id in regenerated:
        entry = components[component_id]
        verification = _get(entry, "verification_report")
        verification_results[component_id] = _to_json(verification)

        license_scan = _get(entry, "license_scan")
        if _get(license_scan, "blocked") is True:
            license_flags.append(
                {"component_id": component_id, "result": _to_json(license_scan)}
            )

        hit_status[component_id] = _get(entry, "hit") is True

        score = _get(verification, "mutation_score")
        if (score is not None and score < 1.0
                and _get(verification, "overall") == "pass"):
            residual_risk.append({
                "component_id": component_id,
                "message": f"mutation_score {score} < 1.0 despite overall=pass",
            })

    secret_flags = []
    secret_scan = _get(report, "secret_scan")
    if _get(secret_scan, "flagged") is True:
        secret_flags.append({"component_id": None, "result": _to_json(secret_scan)})

    capability_scenarios = {
        capability_id: _to_json(_get(capabilities[capability_id],
                                     "capability_scenario_report"))
        for capability_id in capabilities
    }

    base = _diff_base(repo_root)

    return {
        "spec_diff": _spec_diff(repo_root, base),
        "changed_requirements": sorted(
            {i for i in changed_ids if _R_ID.fullmatch(i)}
        ),
        "regenerated_components": regenerated,
        "verification_results": verification_results,
        "compliance_flags": {
            "license_scan": license_flags,
            "secret_scan": secret_flags,
        },
        "provenance_hit_status": hit_status,
        "capability_scenarios": capability_scenarios,
        "exemption_changes": _exemption_changes(repo_root, base),
        "screenshots": _screenshots(repo_root, regenerated),
        "residual_risk": residual_risk,
    }


# ---------------------------------------------------------------------------
# Markdown rendering (R-PACKET-012)
# ---------------------------------------------------------------------------

def _dump(value) -> str:
    return json.dumps(value, sort_keys=True)


def _fence(text: str) -> str:
    runs = [len(r) for r in re.findall(r"`+", text)]
    return "`" * max([3] + [n + 1 for n in runs])


def render_markdown(packet: dict) -> str:
    out = ["# Review Packet", ""]

    out += ["## Spec Diff", ""]
    diff = packet["spec_diff"].rstrip("\n")
    if diff:
        fence = _fence(diff)
        out += [fence + "diff", diff, fence]
    else:
        out.append("_No spec changes._")
    out.append("")

    out += ["## Changed Requirements", ""]
    out += [f"- {r}" for r in packet["changed_requirements"]] or ["_None._"]
    out.append("")

    out += ["## Regenerated Components", ""]
    out += [f"- {c}" for c in packet["regenerated_components"]] or ["_None._"]
    out.append("")

    out += ["## Verification Results", ""]
    out += [
        f"- {cid}: {_dump(result)}"
        for cid, result in packet["verification_results"].items()
    ] or ["_None._"]
    out.append("")

    out += ["## Screenshots", ""]
    shots = []
    for cid, paths in packet["screenshots"].items():
        prefix = f".hotdocs/screenshots/{_slug(cid)}/"
        shots += [f"- {cid}: ![{p[len(prefix):]}]({p})" for p in paths]
    out += shots or ["_No screenshots._"]
    out += [SCREENSHOT_NOTE, ""]

    out += ["## Compliance Flags", ""]
    out += ["### License Scan", ""]
    out += [
        f"- {e['component_id']}: {_dump(e['result'])}"
        for e in packet["compliance_flags"]["license_scan"]
    ] or ["_Clean._"]
    out.append("")
    out += ["### Secret Scan", ""]
    out += [
        f"- repository: {_dump(e['result'])}"
        for e in packet["compliance_flags"]["secret_scan"]
    ] or ["_Clean._"]
    out.append("")

    out += ["## Provenance Hit Status", ""]
    out += [
        f"- {cid}: hit={'true' if hit else 'false'}"
        for cid, hit in packet["provenance_hit_status"].items()
    ] or ["_None._"]
    out.append("")

    out += ["## Capability Scenarios", ""]
    out += [
        f"- {pid}: {_dump(report)}"
        for pid, report in packet["capability_scenarios"].items()
    ] or ["_None._"]
    out.append("")

    exemptions = packet["exemption_changes"]
    out += ["## Exemption Changes", ""]
    out.append("**Sealed:** " + (", ".join(exemptions["sealed"]) or "_none_"))
    out.append("")
    out.append("**Pinned Overrides:** "
               + (", ".join(exemptions["pinned_overrides"]) or "_none_"))
    out.append("")

    out += ["## Residual Risk", ""]
    out += [
        f"- {r['component_id']}: {r['message']}"
        for r in packet["residual_risk"]
    ] or ["_None._"]

    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# CLI (R-PACKET-012)
# ---------------------------------------------------------------------------

class _UsageError(Exception):
    pass


def _parse(argv: list) -> tuple:
    if argv[:2] != ["review-packet", "build"]:
        raise _UsageError("no subcommand")
    changed = []
    repo_root = "."
    fmt = "markdown"
    tokens = argv[2:]
    i = 0
    while i < len(tokens):
        token = tokens[i]
        name, eq, value = token.partition("=")
        if name not in ("--changed", "--repo-root", "--format"):
            raise _UsageError(f"unknown argument {token}")
        if not eq:
            if i + 1 >= len(tokens):
                raise _UsageError(f"{name} needs a value")
            i += 1
            value = tokens[i]
        if name == "--changed":
            changed.append(value)
        elif name == "--repo-root":
            repo_root = value
        else:
            fmt = value
        i += 1
    if not changed:
        raise _UsageError("--changed is required")
    if fmt not in ("markdown", "json"):
        raise _UsageError(f"invalid --format {fmt}")
    return changed, Path(repo_root), fmt


def main(argv: list | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        changed, repo_root, fmt = _parse(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    try:
        packet = build_review_packet(changed, repo_root)
    except Exception as exc:  # a required upstream result was missing
        print(str(exc), file=sys.stderr)
        return 1
    if fmt == "json":
        print(json.dumps(packet, indent=2, sort_keys=True))
    else:
        sys.stdout.write(render_markdown(packet))
    return 0


if __name__ == "__main__":
    sys.exit(main())
