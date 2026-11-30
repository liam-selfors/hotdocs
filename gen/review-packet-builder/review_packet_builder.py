"""Review Packet Builder: assembles the human-readable review summary for a merge."""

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

_COMPONENT_MD = re.compile(r"specs/components/([^/]+)/component\.md")
_OVERRIDES = re.compile(r"gen/([^/]+)/\.overrides\.json")
_R_ID = re.compile(r"R-[A-Za-z0-9-]+")


# --------------------------------------------------------------------------
# Value helpers
# --------------------------------------------------------------------------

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
        return {f.name: _to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if hasattr(value, "__dict__"):
        return {str(k): _to_json(v) for k, v in vars(value).items()}
    return value


# --------------------------------------------------------------------------
# Dependency loading
# --------------------------------------------------------------------------

def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent
    return None


def _load_tracker(repo_root: Path):
    rel = Path("gen") / "provenance-tracker"
    directory = repo_root / rel
    if not directory.is_dir():
        directory = _tool_root() / rel
    path = directory / "provenance_tracker.py"
    name = "provenance_tracker"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------
# Git helpers (every failure is treated as an empty result)
# --------------------------------------------------------------------------

def _git(repo_root: Path, *args):
    env = dict(os.environ)
    env["GIT_CEILING_DIRECTORIES"] = str(Path(repo_root).resolve().parent)
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
    except OSError:
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _default_branch(repo_root: Path):
    candidates = []
    ref = _git(repo_root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if ref and ref.strip():
        candidates.append(ref.strip())
    candidates += ["main", "master"]
    for candidate in candidates:
        if _git(repo_root, "rev-parse", "--verify", "--quiet", candidate + "^{commit}") is not None:
            return candidate
    return None


def _diff_base(repo_root: Path):
    """Return (base, head) or (None, None) when HEAD cannot be resolved."""
    head_out = _git(repo_root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    if head_out is None:
        return None, None
    head = head_out.strip()
    base = None
    branch = _default_branch(repo_root)
    if branch is not None:
        out = _git(repo_root, "merge-base", "HEAD", branch)
        if out is not None:
            base = out.strip()
    if base is None or base == head:
        base = EMPTY_TREE
    return base, head


def _sealed_at(repo_root: Path, rev: str, path: str) -> bool:
    text = _git(repo_root, "show", f"{rev}:{path}")
    if text is None:
        return False
    match = re.match(r"---\s*\n(.*?)\n---", text, re.S)
    if not match:
        return False
    for line in match.group(1).splitlines():
        if line.startswith("sealed:"):
            return line.partition(":")[2].strip().lower() == "true"
    return False


def _exemption_changes(repo_root: Path, base, head):
    sealed = set()
    overrides = set()
    if base is None:
        return {"sealed": [], "pinned_overrides": []}
    out = _git(repo_root, "diff", "--name-status", "--no-renames", base, head)
    for line in (out or "").splitlines():
        status, _, path = line.partition("\t")
        if status == "D":
            continue
        m = _COMPONENT_MD.fullmatch(path)
        if m:
            log = _git(repo_root, "log", "--follow", "--format=%H", "HEAD", "--", path)
            commits = [c for c in (log or "").splitlines() if c.strip()]
            if commits and _sealed_at(repo_root, head, path) and not _sealed_at(
                repo_root, commits[-1].strip(), path
            ):
                sealed.add("comp-" + m.group(1))
            continue
        m = _OVERRIDES.fullmatch(path)
        if m and status == "A":
            overrides.add("comp-" + m.group(1))
    return {"sealed": sorted(sealed), "pinned_overrides": sorted(overrides)}


# --------------------------------------------------------------------------
# Packet assembly
# --------------------------------------------------------------------------

def _screenshots(repo_root: Path, component_ids):
    result = {}
    for cid in component_ids:
        slug = cid[len("comp-"):] if cid.startswith("comp-") else cid
        directory = repo_root / ".hotdocs" / "screenshots" / slug
        result[cid] = sorted(
            p.relative_to(repo_root).as_posix() for p in directory.rglob("*.png")
        )
    return result


def _residual_risk(verification_results):
    risks = []
    for cid, report in verification_results.items():
        if report is None:
            continue
        score = _get(report, "mutation_score")
        if _get(report, "overall") == "pass" and score is not None and score < 1.0:
            risks.append({
                "component_id": cid,
                "message": f"mutation_score {score} < 1.0 despite overall=pass",
            })
    return risks


def build_review_packet(changed_ids, repo_root):
    repo_root = Path(repo_root)
    tracker = _load_tracker(repo_root)
    report = tracker.check_readiness(repo_root, changed_ids=list(changed_ids))

    components = _get(report, "components") or {}
    capabilities = _get(report, "capabilities") or {}
    regenerated = sorted(components.keys())

    verification_results = {}
    license_flags = []
    provenance_hit_status = {}
    for cid in regenerated:
        entry = components[cid]
        verification_results[cid] = _to_json(_get(entry, "verification_report"))
        license_scan = _get(entry, "license_scan")
        if license_scan is not None and _get(license_scan, "blocked") is True:
            license_flags.append({"component_id": cid, "result": _to_json(license_scan)})
        provenance_hit_status[cid] = bool(_get(entry, "hit"))

    secret_flags = []
    repo_scan = _get(report, "secret_scan")
    if repo_scan is not None and _get(repo_scan, "flagged") is True:
        secret_flags.append({"component_id": None, "result": _to_json(repo_scan)})

    capability_scenarios = {
        pid: _to_json(_get(capabilities[pid], "capability_scenario_report"))
        for pid in sorted(capabilities.keys())
    }

    base, head = _diff_base(repo_root)
    spec_diff = ""
    if base is not None:
        spec_diff = _git(
            repo_root, "diff", "--no-color", "--no-ext-diff", base, head, "--", "specs/"
        ) or ""

    return {
        "spec_diff": spec_diff,
        "changed_requirements": [i for i in changed_ids if _R_ID.fullmatch(i)],
        "regenerated_components": regenerated,
        "verification_results": verification_results,
        "compliance_flags": {"license_scan": license_flags, "secret_scan": secret_flags},
        "provenance_hit_status": provenance_hit_status,
        "capability_scenarios": capability_scenarios,
        "exemption_changes": _exemption_changes(repo_root, base, head),
        "screenshots": _screenshots(repo_root, regenerated),
        "residual_risk": _residual_risk(verification_results),
    }


# --------------------------------------------------------------------------
# Markdown rendering
# --------------------------------------------------------------------------

def _dumps(value):
    return json.dumps(value, sort_keys=True)


def render_markdown(packet) -> str:
    lines = ["# Review Packet", ""]

    lines += ["## Spec Diff", ""]
    if packet["spec_diff"]:
        lines += ["```diff", packet["spec_diff"].rstrip("\n"), "```"]
    else:
        lines.append("_No spec changes._")
    lines.append("")

    lines += ["## Changed Requirements", ""]
    lines += [f"- {rid}" for rid in packet["changed_requirements"]] or ["_None._"]
    lines.append("")

    lines += ["## Regenerated Components", ""]
    lines += [f"- {cid}" for cid in packet["regenerated_components"]] or ["_None._"]
    lines.append("")

    lines += ["## Verification Results", ""]
    lines += [
        f"- {cid}: {_dumps(report)}" for cid, report in packet["verification_results"].items()
    ] or ["_None._"]
    lines.append("")

    lines += ["## Screenshots", ""]
    shot_lines = []
    for cid, paths in packet["screenshots"].items():
        slug = cid[len("comp-"):] if cid.startswith("comp-") else cid
        prefix = f".hotdocs/screenshots/{slug}/"
        for path in paths:
            shot_lines.append(f"- {cid}: ![{path[len(prefix):]}]({path})")
    lines += shot_lines or ["_No screenshots._"]
    lines.append(
        "Screenshots are local files under .hotdocs/ (not committed); "
        "attach them to the PR to show them there."
    )
    lines.append("")

    lines += ["## License and Secret Scan", "", "### License Scan", ""]
    lines += [
        f"- {e['component_id']}: {_dumps(e['result'])}"
        for e in packet["compliance_flags"]["license_scan"]
    ] or ["_Clean — nothing blocked._"]
    lines += ["", "### Secret Scan", ""]
    lines += [
        f"- repository: {_dumps(e['result'])}"
        for e in packet["compliance_flags"]["secret_scan"]
    ] or ["_Clean — nothing flagged._"]
    lines.append("")

    lines += ["## Provenance Hit Status", ""]
    lines += [
        f"- {cid}: hit={'true' if hit else 'false'}"
        for cid, hit in packet["provenance_hit_status"].items()
    ] or ["_None._"]
    lines.append("")

    lines += ["## Capability Scenarios", ""]
    lines += [
        f"- {pid}: {_dumps(rep)}" for pid, rep in packet["capability_scenarios"].items()
    ] or ["_None._"]
    lines.append("")

    exemptions = packet["exemption_changes"]
    lines += ["## Exemption Changes", ""]
    lines.append("**Sealed:** " + (", ".join(exemptions["sealed"]) or "none"))
    lines.append("**Pinned Overrides:** " + (", ".join(exemptions["pinned_overrides"]) or "none"))
    lines.append("")

    lines += ["## Residual Risk", ""]
    lines += [
        f"- {r['component_id']}: {r['message']}" for r in packet["residual_risk"]
    ] or ["_None._"]

    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

class _UsageError(Exception):
    pass


def _parse(argv):
    if argv[:2] != ["review-packet", "build"]:
        raise _UsageError("expected subcommand 'review-packet build'")
    changed = []
    repo_root = None
    fmt = "markdown"
    tokens = argv[2:]
    i = 0
    while i < len(tokens):
        token = tokens[i]
        name, eq, value = token.partition("=")
        if name not in ("--changed", "--repo-root", "--format"):
            raise _UsageError(f"unknown argument: {token}")
        if not eq:
            if i + 1 >= len(tokens):
                raise _UsageError(f"{name} requires a value")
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
        raise _UsageError(f"invalid --format: {fmt}")
    return changed, repo_root, fmt


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    try:
        changed, repo_root, fmt = _parse(list(argv))
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    root = Path(repo_root) if repo_root is not None else Path.cwd()
    try:
        packet = build_review_packet(changed, root)
    except Exception as exc:  # a required upstream result was missing
        print(str(exc), file=sys.stderr)
        return 1
    if fmt == "json":
        print(json.dumps(packet, indent=2, sort_keys=True))
    else:
        sys.stdout.write(render_markdown(packet))
    return 0
