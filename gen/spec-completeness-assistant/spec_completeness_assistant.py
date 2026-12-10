"""Spec Completeness Assistant: advisory completeness and redundancy checks.

Runs cheap deterministic checks first (lint, blast radius, spec-reviewer's
deterministic criterion check), then, with a model, one completeness call
and at most one redundancy call. Never gates anything (R-ASSIST-006).
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

USAGE = (
    "usage: hotdocs assist --changed=<spec-id>... [--repo-root=<dir>] "
    "[--format=json|text] [--model=<model>]"
)

_ID_RE = re.compile(r"R-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]+[a-z]?")
_WORD_RE = re.compile(r"[a-z0-9_]{3,}")
_THRESHOLD = 0.35
_TOP_N = 5


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


def _finding_dict(finding):
    if isinstance(finding, dict):
        return finding
    out = {
        "rule_id": _get(finding, "rule_id"),
        "severity": _get(finding, "severity"),
        "file": _get(finding, "file"),
        "line": _get(finding, "line"),
        "message": _get(finding, "message"),
    }
    rationale = _get(finding, "rationale")
    if rationale is not None:
        out["rationale"] = rationale
    return out


@dataclass
class CompletenessReport:
    lint_findings: list = field(default_factory=list)
    halted: bool = False
    predicted_blast_radius: list = field(default_factory=list)
    criterion_reviews: dict = field(default_factory=dict)
    completeness_score: float | None = None
    completeness_rationale: str | None = None
    redundancy_flags: list = field(default_factory=list)
    degraded: bool = False

    def to_dict(self):
        return {
            "lint_findings": [_finding_dict(f) for f in self.lint_findings],
            "halted": self.halted,
            "predicted_blast_radius": list(self.predicted_blast_radius),
            "criterion_reviews": dict(self.criterion_reviews),
            "completeness_score": self.completeness_score,
            "completeness_rationale": self.completeness_rationale,
            "redundancy_flags": [dict(e) for e in self.redundancy_flags],
            "degraded": self.degraded,
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get(obj, key):
    if isinstance(obj, Mapping):
        return obj.get(key)
    return getattr(obj, key, None)


def _tool_root():
    here = Path(os.path.abspath(__file__))
    return next(p.parent for p in here.parents if p.name == "gen")


def _load(repo_root, slug, module_name):
    directory = Path(repo_root) / "gen" / slug
    if not directory.is_dir():
        directory = _tool_root() / "gen" / slug
    path = directory / f"{module_name}.py"
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _read(path):
    return Path(path).read_text(encoding="utf-8")


def _scan_changes(repo_root, changed_ids):
    """Return (changed slugs, changed requirements as (rid, path, slug))."""
    comps_dir = Path(repo_root) / "specs" / "components"
    slugs = []
    reqs = []
    seen_reqs = set()

    def add_slug(slug):
        if slug not in slugs:
            slugs.append(slug)

    def add_req(path):
        rid = path.stem
        if rid not in seen_reqs:
            seen_reqs.add(rid)
            reqs.append((rid, path, path.parent.parent.name))

    for cid in changed_ids:
        if cid.startswith("comp-"):
            slug = cid[len("comp-"):]
            directory = comps_dir / slug
            if directory.is_dir():
                add_slug(slug)
                for path in sorted((directory / "requirements").glob("*.md")):
                    add_req(path)
        else:
            req_hits = sorted(comps_dir.glob(f"*/requirements/{cid}.md"))
            ac_hits = sorted(comps_dir.glob(f"*/acceptance/{cid}.md"))
            for path in req_hits:
                add_slug(path.parent.parent.name)
                add_req(path)
            for path in ac_hits:
                add_slug(path.parent.parent.name)
    return slugs, reqs


def _covers(text, rid):
    for line in text.splitlines():
        _, sep, rest = line.partition("Covers:")
        if sep and rid in _ID_RE.findall(rest):
            return True
    return False


def _covering_criteria(repo_root, slug, rid):
    acc_dir = Path(repo_root) / "specs" / "components" / slug / "acceptance"
    out = []
    for path in sorted(acc_dir.glob("*.md")):
        text = _read(path)
        if _covers(text, rid):
            out.append((path.stem, text))
    return out


def _rel_file(file, repo_root):
    full = Path(repo_root) / str(file)
    return Path(os.path.relpath(full, repo_root)).as_posix()


def _inside(finding, repo_root, slugs):
    rel = _rel_file(_get(finding, "file"), repo_root)
    return any(rel.startswith(f"specs/components/{slug}/") for slug in slugs)


def _words(text):
    return set(_WORD_RE.findall(_ID_RE.sub("", text).lower()))


def _jaccard(a, b):
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


def _candidates(repo_root, reqs):
    """Return list of (new_id, new_text, other_id, other_text) candidate pairs."""
    comps_dir = Path(repo_root) / "specs" / "components"
    changed = {rid for rid, _, _ in reqs}
    others = [
        (path.stem, _read(path))
        for path in sorted(comps_dir.glob("*/requirements/*.md"))
        if path.stem not in changed
    ]
    other_words = [(oid, otext, _words(otext)) for oid, otext in others]
    pairs = []
    for rid, path, _ in reqs:
        text = _read(path)
        words = _words(text)
        scored = []
        for oid, otext, owords in other_words:
            score = _jaccard(words, owords)
            if score >= _THRESHOLD:
                scored.append((-score, oid, otext))
        scored.sort(key=lambda s: (s[0], s[1]))
        for _, oid, otext in scored[:_TOP_N]:
            pairs.append((rid, text, oid, otext))
    return pairs


def _unwrap(text):
    stripped = text.strip()
    lines = stripped.splitlines()
    if (
        len(lines) >= 2
        and lines[0].strip() in ("```", "```json")
        and lines[-1].strip() == "```"
    ):
        return "\n".join(lines[1:-1])
    return stripped


def _reply_json(response):
    if _get(response, "model_call_error"):
        return None
    text = _get(response, "text")
    if not isinstance(text, str):
        return None
    try:
        return json.loads(_unwrap(text))
    except ValueError:
        return None


def _parse_completeness(response):
    data = _reply_json(response)
    if not isinstance(data, dict):
        return None, None
    score = data.get("completeness_score")
    rationale = data.get("completeness_rationale")
    if (
        not isinstance(score, (int, float))
        or isinstance(score, bool)
        or not isinstance(rationale, str)
        or not rationale
    ):
        return None, None
    return max(0.0, min(1.0, float(score))), rationale


def _parse_redundancy(response, candidate_ids):
    data = _reply_json(response)
    if not isinstance(data, dict) or not isinstance(data.get("redundancy_flags"), list):
        return []
    flags = []
    keys = ("new_requirement", "overlaps_with", "rationale")
    for entry in data["redundancy_flags"]:
        if not isinstance(entry, dict):
            continue
        values = [entry.get(k) for k in keys]
        if not all(isinstance(v, str) and v for v in values):
            continue
        if (values[0], values[1]) not in candidate_ids:
            continue
        flags.append(dict(zip(keys, values)))
    return flags


def _completeness_prompt(repo_root, reqs, invisible, lint_inside):
    parts = [
        "You are reviewing a spec change on a feature branch for completeness,",
        "before it is submitted to the merge pipeline.",
        "",
        "## Changed requirements and their covering criteria",
        "",
    ]
    for rid, path, slug in reqs:
        parts.append(f"### Requirement {rid}")
        parts.append(_read(path))
        criteria = _covering_criteria(repo_root, slug, rid)
        if criteria:
            for cid, ctext in criteria:
                parts.append(f"#### Covering criterion {cid}")
                parts.append(ctext)
        else:
            parts.append(f"No acceptance criterion covers {rid}.")
        parts.append("")
    parts.append("## invisible_reference findings for the changed components")
    for comp_id, finding in invisible:
        parts.append(
            f"- {comp_id}: {_get(finding, 'criterion_id')}: "
            f"`{_get(finding, 'token')}`: {_get(finding, 'message')}"
        )
    parts.append("")
    parts.append("## Lint findings inside the changed components")
    for finding in lint_inside:
        parts.append(
            f"- {_get(finding, 'file')}:{_get(finding, 'line')}: "
            f"{_get(finding, 'rule_id')} [{_get(finding, 'severity')}]: "
            f"{_get(finding, 'message')}"
        )
    parts.append("")
    parts.append("## Questions")
    parts.append(
        "1. Do each changed requirement's covering criteria check what the "
        "requirement states?"
    )
    parts.append(
        "2. Does a dependent component's interface/ need a matching update "
        "that was not made?"
    )
    parts.append(
        "3. Does any criterion expect behavior that no requirement states?"
    )
    parts.append("")
    parts.append(
        "Reply with only a JSON object of the form "
        '{"completeness_score": <number from 0.0 to 1.0>, '
        '"completeness_rationale": "<text>"}.'
    )
    return "\n".join(parts)


def _redundancy_prompt(pairs):
    parts = [
        "Each pair below holds a changed requirement and an existing requirement",
        "elsewhere in the spec corpus. Say which pairs describe the same behavior.",
        "",
    ]
    for index, (rid, text, oid, otext) in enumerate(pairs, 1):
        parts.append(f"## Pair {index}: {rid} (changed) / {oid} (existing)")
        parts.append(f"### {rid}")
        parts.append(text)
        parts.append(f"### {oid}")
        parts.append(otext)
        parts.append("")
    parts.append(
        "Reply with only a JSON object of the form "
        '{"redundancy_flags": [{"new_requirement": "<changed R-id>", '
        '"overlaps_with": "<existing R-id>", "rationale": "<text>"}, ...]}, '
        "listing only the pairs that describe the same behavior."
    )
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------


def assist(changed_ids, repo_root, model=None, *, llm_backend=None):
    degraded = model is None
    slugs, reqs = _scan_changes(repo_root, changed_ids)

    reviewer = _load(repo_root, "spec-reviewer", "spec_reviewer")
    judge = None
    if model is not None:
        judge = reviewer.glossary_judge(model, llm_backend)

    linter = _load(repo_root, "spec-linter", "spec_linter")
    lint_report = linter.lint(None, repo_root, judge=judge)
    lint_findings = list(_get(lint_report, "findings"))

    lint_inside = [f for f in lint_findings if _inside(f, repo_root, slugs)]
    if any(_get(f, "severity") == "fail" for f in lint_inside):
        return CompletenessReport(
            lint_findings=lint_findings,
            halted=True,
            degraded=degraded,
        )

    analyzer = _load(repo_root, "impact-analyzer", "impact_analyzer")
    blast = analyzer.compute_blast_radius(changed_ids, repo_root)
    if _get(blast, "precondition_error") is not None:
        radius = []
    else:
        radius = [_get(entry, "component_id") for entry in _get(blast, "impacted")]

    reviews = {}
    for component_id in radius:
        try:
            result = reviewer.check([component_id], repo_root)
            reviews[component_id] = (
                result.to_dict() if hasattr(result, "to_dict") else dict(result)
            )
        except Exception as exc:  # noqa: BLE001 - R-ASSIST-003
            reviews[component_id] = {"error": str(exc)}

    report = CompletenessReport(
        lint_findings=lint_findings,
        halted=False,
        predicted_blast_radius=radius,
        criterion_reviews=reviews,
        degraded=degraded,
    )
    if model is None:
        return report

    endpoint = _load(repo_root, "llm-endpoint", "llm_endpoint")

    invisible = []
    for slug in slugs:
        comp_id = f"comp-{slug}"
        for finding in _get(reviews.get(comp_id), "findings") or []:
            if _get(finding, "kind") == "invisible_reference":
                invisible.append((comp_id, finding))

    prompt = _completeness_prompt(repo_root, reqs, invisible, lint_inside)
    response = endpoint.complete(prompt, model, backend=llm_backend)
    score, rationale = _parse_completeness(response)
    report.completeness_score = score
    report.completeness_rationale = rationale

    pairs = _candidates(repo_root, reqs)
    if pairs:
        candidate_ids = {(rid, oid) for rid, _, oid, _ in pairs}
        response = endpoint.complete(_redundancy_prompt(pairs), model, backend=llm_backend)
        report.redundancy_flags = _parse_redundancy(response, candidate_ids)

    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

_FLAGS = ("--changed", "--repo-root", "--format", "--model")


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _render_text(data):
    lines = [f"lint findings: {len(data['lint_findings'])}"]
    for f in data["lint_findings"]:
        lines.append(
            f"  {f.get('file')}:{f.get('line')}: {f.get('rule_id')} "
            f"[{f.get('severity')}]: {f.get('message')}"
        )
    lines.append(f"halted: {str(data['halted']).lower()}")
    lines.append("predicted blast radius:")
    for comp_id in data["predicted_blast_radius"]:
        count = len(_get(data["criterion_reviews"].get(comp_id), "findings") or [])
        lines.append(f"  {comp_id}: {count} criterion review findings")
    if data["completeness_score"] is not None:
        lines.append(f"completeness_score: {str(data['completeness_score'])}")
        lines.append(f"completeness_rationale: {data['completeness_rationale']}")
    for entry in data["redundancy_flags"]:
        lines.append(
            f"redundancy: {entry['new_requirement']} overlaps "
            f"{entry['overlaps_with']}: {entry['rationale']}"
        )
    lines.append(f"degraded: {str(data['degraded']).lower()}")
    return "\n".join(lines)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    changed = []
    repo_root = "."
    fmt = "text"
    model = None
    i = 0
    while i < len(argv):
        token = argv[i]
        name, eq, value = token.partition("=")
        if name not in _FLAGS:
            return _usage_error(f"unknown argument: {token}")
        if not eq:
            if i + 1 >= len(argv):
                return _usage_error(f"{name} requires a value")
            i += 1
            value = argv[i]
        if name == "--changed":
            changed.extend(part for part in value.split(",") if part)
        elif name == "--repo-root":
            repo_root = value
        elif name == "--format":
            fmt = value
        else:
            model = value
        i += 1
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    if not changed:
        return _usage_error("--changed is required")

    report = assist(changed, Path(repo_root), model)
    data = report.to_dict()
    if fmt == "json":
        print(json.dumps(data, indent=2))
    else:
        print(_render_text(data))
    return 1 if report.halted else 0


if __name__ == "__main__":
    sys.exit(main())
