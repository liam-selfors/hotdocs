"""Review Packet Builder: formats already-computed results into one reviewable packet."""

import importlib.util
import json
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

_VALUE_FLAGS = ("--changed", "--repo-root", "--format")
_FORMATS = ("markdown", "json")


# ---------------------------------------------------------------------------
# Dependency loading (R-PACKET-013)
# ---------------------------------------------------------------------------

def _tool_root():
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_tracker(repo_root):
    module_dir = Path(repo_root) / "gen" / "provenance-tracker"
    if not module_dir.is_dir():
        module_dir = _tool_root() / "gen" / "provenance-tracker"
    name = "provenance_tracker"
    spec = importlib.util.spec_from_file_location(
        name, str(module_dir / "provenance_tracker.py")
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _plain(value):
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, "__dict__"):
        return _plain(vars(value))
    return value


# ---------------------------------------------------------------------------
# Git (R-PACKET-001, R-PACKET-007, R-PACKET-009)
# ---------------------------------------------------------------------------

def _git(repo_root, args):
    """Run git in repo_root; any failure yields an empty result."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return ""
    if proc.returncode != 0:
        return ""
    return proc.stdout


def _diff_base(repo_root):
    head = _git(repo_root, ["rev-parse", "HEAD"]).strip()
    origin_head = _git(
        repo_root, ["symbolic-ref", "--short", "refs/remotes/origin/HEAD"]
    ).strip()
    merge_base = ""
    for candidate in (origin_head, "main", "master"):
        if candidate and not merge_base:
            merge_base = _git(repo_root, ["merge-base", candidate, "HEAD"]).strip()
    if merge_base and merge_base != head:
        return merge_base
    return EMPTY_TREE


def _spec_diff(repo_root, base):
    return _git(
        repo_root,
        ["diff", "--no-color", "--no-ext-diff", base, "HEAD", "--", "specs/"],
    )


def _is_sealed(repo_root, rev, path):
    text = _git(repo_root, ["show", f"{rev}:{path}"])
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            return False
        match = re.match(r"^sealed\s*:\s*(.*?)\s*$", line)
        if match:
            return match.group(1).strip("'\"").lower() == "true"
    return False


def _first_commit(repo_root, path):
    revs = _git(repo_root, ["log", "--follow", "--format=%H", "--", path]).split()
    return "".join(revs[-1:])


def _exemption_changes(repo_root, base):
    paths = _git(
        repo_root, ["diff", "--name-only", "--no-renames", base, "HEAD"]
    ).splitlines()
    sealed = set()
    overrides = set()
    for path in paths:
        component_md = re.fullmatch(r"specs/components/([^/]+)/component\.md", path)
        override = re.fullmatch(r"gen/([^/]+)/\.overrides\.json", path)
        if component_md:
            if _is_sealed(repo_root, "HEAD", path) and not _is_sealed(
                repo_root, _first_commit(repo_root, path), path
            ):
                sealed.add("comp-" + component_md.group(1))
        if override:
            at_head = _git(repo_root, ["ls-tree", "--name-only", "HEAD", "--", path])
            at_base = _git(repo_root, ["ls-tree", "--name-only", base, "--", path])
            if at_head.strip() and not at_base.strip():
                overrides.add("comp-" + override.group(1))
    return {"sealed": sorted(sealed), "pinned_overrides": sorted(overrides)}


# ---------------------------------------------------------------------------
# Packet
# ---------------------------------------------------------------------------

def _screenshots(repo_root, component_ids):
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
    report = tracker.check_readiness(repo_root, list(changed_ids))

    components = _get(report, "components") or {}
    capabilities = _get(report, "capabilities") or {}
    component_ids = sorted(components)

    verification_results = {
        cid: _plain(_get(components[cid], "verification_report"))
        for cid in component_ids
    }

    license_flags = []
    for cid in component_ids:
        scan = _get(components[cid], "license_scan")
        if _get(scan, "blocked"):
            license_flags.append({"component_id": cid, "result": _plain(scan)})

    secret = _get(report, "secret_scan")
    secret_flags = []
    if _get(secret, "flagged"):
        secret_flags.append({"component_id": None, "result": _plain(secret)})

    base = _diff_base(repo_root)

    return {
        "spec_diff": _spec_diff(repo_root, base),
        "changed_requirements": sorted(
            {i for i in changed_ids if re.fullmatch(r"R-[A-Z0-9][A-Z0-9-]*", i)}
        ),
        "regenerated_components": component_ids,
        "verification_results": verification_results,
        "compliance_flags": {
            "license_scan": license_flags,
            "secret_scan": secret_flags,
        },
        "provenance_hit_status": {
            cid: bool(_get(components[cid], "hit")) for cid in component_ids
        },
        "capability_scenarios": {
            pid: _plain(_get(capabilities[pid], "capability_scenario_report"))
            for pid in sorted(capabilities)
        },
        "exemption_changes": _exemption_changes(repo_root, base),
        "screenshots": _screenshots(repo_root, component_ids),
        "residual_risk": _residual_risk(verification_results),
    }


# ---------------------------------------------------------------------------
# Markdown rendering (R-PACKET-012, R-PACKET-014)
# ---------------------------------------------------------------------------

def _dump(value):
    return json.dumps(value, sort_keys=True)


def _or_none(lines):
    return lines or ["_None._"]


def render_markdown(packet):
    out = ["# Review Packet", ""]

    out += ["## Spec Diff", "", "```diff", packet["spec_diff"].rstrip("\n"), "```", ""]

    out += ["## Changed Requirements", ""]
    out += _or_none([f"- {rid}" for rid in packet["changed_requirements"]])
    out.append("")

    out += ["## Regenerated Components", ""]
    out += _or_none([f"- {cid}" for cid in packet["regenerated_components"]])
    out.append("")

    out += ["## Verification Results", ""]
    out += _or_none([
        f"- {cid}: {_dump(report)}"
        for cid, report in packet["verification_results"].items()
    ])
    out.append("")

    out += ["## Screenshots", ""]
    shots = []
    for cid, paths in packet["screenshots"].items():
        slug = cid[len("comp-"):] if cid.startswith("comp-") else cid
        prefix = f".hotdocs/screenshots/{slug}/"
        shots += [f"- {cid}: ![{p[len(prefix):]}]({p})" for p in paths]
    out += shots or ["_No screenshots._"]
    out += [SCREENSHOT_NOTE, ""]

    flags = packet["compliance_flags"]
    out += ["## License and Secret Scans", "", "### License Scan", ""]
    out += [
        f"- {e['component_id']}: {_dump(e['result'])}" for e in flags["license_scan"]
    ] or ["_Clean._"]
    out += ["", "### Secret Scan", ""]
    out += [
        f"- repository: {_dump(e['result'])}" for e in flags["secret_scan"]
    ] or ["_Clean._"]
    out.append("")

    out += ["## Provenance Hit Status", ""]
    out += _or_none([
        f"- {cid}: hit={'true' if hit else 'false'}"
        for cid, hit in packet["provenance_hit_status"].items()
    ])
    out.append("")

    out += ["## Capability Scenarios", ""]
    out += _or_none([
        f"- {pid}: {_dump(report)}"
        for pid, report in packet["capability_scenarios"].items()
    ])
    out.append("")

    exemptions = packet["exemption_changes"]
    out += [
        "## Exemption Changes",
        "",
        f"**Sealed:** {', '.join(exemptions['sealed']) or '(none)'}",
        "",
        f"**Pinned Overrides:** {', '.join(exemptions['pinned_overrides']) or '(none)'}",
        "",
    ]

    out += ["## Residual Risk", ""]
    out += _or_none([
        f"- {r['component_id']}: {r['message']}" for r in packet["residual_risk"]
    ])

    return "\n".join(out)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    if args[:2] != ["review-packet", "build"]:
        return _usage_error("expected subcommand 'review-packet build'")

    changed = []
    repo_root = Path.cwd()
    fmt = "markdown"
    rest = args[2:]
    i = 0
    while i < len(rest):
        token = rest[i]
        flag, sep, value = token.partition("=")
        if flag not in _VALUE_FLAGS:
            return _usage_error(f"unknown argument: {token}")
        if not sep:
            if i + 1 >= len(rest):
                return _usage_error(f"{flag} requires a value")
            i += 1
            value = rest[i]
        if flag == "--changed":
            changed.append(value)
        elif flag == "--repo-root":
            repo_root = Path(value)
        else:
            fmt = value
        i += 1

    if not changed:
        return _usage_error("--changed is required")
    if fmt not in _FORMATS:
        return _usage_error(f"invalid --format: {fmt}")

    try:
        packet = build_review_packet(changed, repo_root)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if fmt == "json":
        print(json.dumps(packet, indent=2, sort_keys=True))
    else:
        print(render_markdown(packet))
    return 0
