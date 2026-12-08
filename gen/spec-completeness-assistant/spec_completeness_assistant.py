"""Spec Completeness Assistant: advisory completeness/redundancy review of a spec change.

Advisory only (R-ASSIST-006): nothing here gates, blocks or exits on behalf of
another component.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

USAGE = (
    "usage: hotdocs assist --changed=<spec-id>... [--repo-root=<dir>] "
    "[--format=json|text] [--model=<model>]"
)

_ID_RE = re.compile(r"R-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]+[a-z]?")
_WORD_RE = re.compile(r"[a-z0-9_]{3,}")
_FINDING_FIELDS = ("rule_id", "severity", "file", "line", "message")
_FLAG_FIELDS = ("new_requirement", "overlaps_with", "rationale")
_THRESHOLD = 0.35
_TOP_N = 5


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _finding_dict(finding):
    if isinstance(finding, dict):
        return finding
    out = {k: _get(finding, k) for k in _FINDING_FIELDS}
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

    def to_dict(self) -> dict:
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


# --------------------------------------------------------------------------
# Dependency loading (R-ASSIST-011)
# --------------------------------------------------------------------------

def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load(repo_root, slug, module):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module}.py"
    spec = importlib.util.spec_from_file_location(module, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module] = mod
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------
# Corpus reading
# --------------------------------------------------------------------------

def _changed(repo_root, changed_ids):
    """Return (changed component slugs, {changed requirement id: path})."""
    comps = Path(repo_root) / "specs" / "components"
    slugs = []
    reqs = {}
    for cid in changed_ids:
        if cid.startswith("comp-"):
            slug = cid[len("comp-"):]
            if slug not in slugs:
                slugs.append(slug)
            for p in sorted((comps / slug / "requirements").glob("*.md")):
                reqs.setdefault(p.stem, p)
            continue
        for p in sorted(comps.glob(f"*/requirements/{cid}.md")) + sorted(
            comps.glob(f"*/acceptance/{cid}.md")
        ):
            slug = p.parent.parent.name
            if slug not in slugs:
                slugs.append(slug)
            if p.parent.name == "requirements":
                reqs.setdefault(cid, p)
    return slugs, reqs


def _covering(req_path, rid):
    out = []
    for p in sorted((req_path.parent.parent / "acceptance").glob("*.md")):
        text = p.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "Covers:" in line and rid in _ID_RE.findall(line.split("Covers:", 1)[1]):
                out.append(text)
                break
    return out


def _inside(finding, repo_root, slugs):
    file = str(_get(finding, "file"))
    p = Path(file)
    if p.is_absolute():
        file = p.relative_to(Path(repo_root)).as_posix()
    file = file.replace("\\", "/")
    return any(file.startswith(f"specs/components/{slug}/") for slug in slugs)


def _words(text):
    return set(_WORD_RE.findall(_ID_RE.sub("", text).lower()))


def _jaccard(a, b):
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def _candidates(repo_root, reqs):
    """Return list of (new_id, other_id, new_text, other_text)."""
    comps = Path(repo_root) / "specs" / "components"
    others = {}
    for p in sorted(comps.glob("*/requirements/*.md")):
        if p.stem not in reqs:
            others.setdefault(p.stem, p.read_text(encoding="utf-8"))
    other_words = {oid: _words(t) for oid, t in others.items()}
    pairs = []
    for rid, path in reqs.items():
        text = path.read_text(encoding="utf-8")
        words = _words(text)
        scored = []
        for oid, ow in other_words.items():
            score = _jaccard(words, ow)
            if score >= _THRESHOLD:
                scored.append((-score, oid))
        scored.sort()
        for _, oid in scored[:_TOP_N]:
            pairs.append((rid, oid, text, others[oid]))
    return pairs


# --------------------------------------------------------------------------
# Model replies (R-ASSIST-010)
# --------------------------------------------------------------------------

def _reply_json(response):
    if _get(response, "model_call_error") is not None:
        return None
    text = _get(response, "text").strip()
    lines = text.splitlines()
    if (
        len(lines) >= 2
        and lines[0].strip() in ("```", "```json")
        and lines[-1].strip() == "```"
    ):
        text = "\n".join(lines[1:-1])
    try:
        return json.loads(text)
    except ValueError:
        return None


def _parse_completeness(response):
    data = _reply_json(response)
    try:
        score = data["completeness_score"]
        rationale = data["completeness_rationale"]
    except (TypeError, KeyError):
        return None, None
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not rationale:
        return None, None
    return max(0.0, min(1.0, float(score))), rationale


def _parse_redundancy(response, candidate_keys):
    data = _reply_json(response)
    try:
        entries = data["redundancy_flags"]
    except (TypeError, KeyError):
        return []
    if not isinstance(entries, list):
        return []
    out = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if not all(entry.get(k) for k in _FLAG_FIELDS):
            continue
        if (entry["new_requirement"], entry["overlaps_with"]) not in candidate_keys:
            continue
        out.append({k: entry[k] for k in _FLAG_FIELDS})
    return out


def _completeness_prompt(reqs, slugs, reviews, inside_findings):
    parts = [
        "You are reviewing a spec change for completeness before it is submitted.",
        "",
        "## Changed requirements and their covering acceptance criteria",
        "",
    ]
    for rid, path in reqs.items():
        parts.append(f"### {rid}")
        parts.append(path.read_text(encoding="utf-8"))
        covering = _covering(path, rid)
        for text in covering:
            parts.append(text)
        if not covering:
            parts.append(f"No acceptance criterion covers {rid}.")
        parts.append("")
    parts.append("## invisible_reference findings for the changed components")
    for slug in slugs:
        review = reviews.get(f"comp-{slug}") or {}
        for f in review.get("findings", []):
            if f.get("kind") == "invisible_reference":
                parts.append(json.dumps(f, sort_keys=True))
    parts.append("")
    parts.append("## Lint findings inside the changed components")
    for f in inside_findings:
        parts.append(json.dumps(_finding_dict(f), sort_keys=True, default=str))
    parts.append("")
    parts.append(
        "Questions:\n"
        "1. Do each changed requirement's acceptance criteria check what the requirement states?\n"
        "2. Does a dependent component's interface/ need a matching update that was not made?\n"
        "3. Does any criterion expect behavior that no requirement states?\n"
        "\n"
        "Reply with only a JSON object of the form "
        '{"completeness_score": <number from 0.0 to 1.0>, '
        '"completeness_rationale": "<text>"}.'
    )
    return "\n".join(parts)


def _redundancy_prompt(pairs):
    parts = [
        "Each pair below holds a changed requirement and an existing requirement "
        "elsewhere in the spec corpus. Decide which pairs describe the same behavior.",
        "",
    ]
    for new_id, other_id, new_text, other_text in pairs:
        parts.append(f"## Pair: {new_id} / {other_id}")
        parts.append(f"### {new_id}")
        parts.append(new_text)
        parts.append(f"### {other_id}")
        parts.append(other_text)
        parts.append("")
    parts.append(
        "Reply with only a JSON object of the form "
        '{"redundancy_flags": [{"new_requirement": "<changed R-id>", '
        '"overlaps_with": "<existing R-id>", "rationale": "<text>"}, ...]}, '
        "listing only the pairs that describe the same behavior."
    )
    return "\n".join(parts)


# --------------------------------------------------------------------------
# assist
# --------------------------------------------------------------------------

def assist(changed_ids, repo_root, model=None, *, llm_backend=None):
    mods = {}

    def dep(slug, module):
        if slug not in mods:
            mods[slug] = _load(repo_root, slug, module)
        return mods[slug]

    degraded = model is None
    judge = None
    if model is not None:
        judge = dep("spec-reviewer", "spec_reviewer").glossary_judge(model, llm_backend)

    lint_report = dep("spec-linter", "spec_linter").lint(None, repo_root, judge=judge)
    findings = list(_get(lint_report, "findings"))

    slugs, reqs = _changed(repo_root, changed_ids)
    inside = [f for f in findings if _inside(f, repo_root, slugs)]

    if any(_get(f, "severity") == "fail" for f in inside):
        return CompletenessReport(
            lint_findings=findings, halted=True, degraded=degraded
        )

    blast_report = dep("impact-analyzer", "impact_analyzer").compute_blast_radius(
        changed_ids, repo_root
    )
    if _get(blast_report, "precondition_error") is not None:
        blast = []
    else:
        blast = [_get(e, "component_id") for e in _get(blast_report, "impacted")]

    reviews = {}
    for cid in blast:
        try:
            review = dep("spec-reviewer", "spec_reviewer").check([cid], repo_root)
            reviews[cid] = _get(review, "to_dict")()
        except Exception as exc:
            reviews[cid] = {"error": str(exc)}

    report = CompletenessReport(
        lint_findings=findings,
        halted=False,
        predicted_blast_radius=blast,
        criterion_reviews=reviews,
        degraded=degraded,
    )
    if model is None:
        return report

    complete = dep("llm-endpoint", "llm_endpoint").complete
    response = complete(
        _completeness_prompt(reqs, slugs, reviews, inside), model, backend=llm_backend
    )
    report.completeness_score, report.completeness_rationale = _parse_completeness(response)

    pairs = _candidates(repo_root, reqs)
    if pairs:
        response = complete(_redundancy_prompt(pairs), model, backend=llm_backend)
        keys = {(a, b) for a, b, _, _ in pairs}
        report.redundancy_flags = _parse_redundancy(response, keys)
    return report


# --------------------------------------------------------------------------
# CLI (R-ASSIST-009)
# --------------------------------------------------------------------------

_FLAGS = ("--changed", "--repo-root", "--format", "--model")


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _render_text(report):
    data = report.to_dict()
    lines = []
    for f in data["lint_findings"]:
        lines.append(
            f"{f.get('rule_id')} {f.get('severity')} "
            f"{f.get('file')}:{f.get('line')} {f.get('message')}"
        )
    if data["halted"]:
        lines.append("halted: a fail finding lies inside a changed component")
    for cid in data["predicted_blast_radius"]:
        review = data["criterion_reviews"].get(cid, {})
        lines.append(f"{cid}: {len(review.get('findings', []))} criterion review findings")
    if data["completeness_score"] is not None:
        lines.append(f"completeness_score: {data['completeness_score']}")
    if data["completeness_rationale"] is not None:
        lines.append(f"completeness_rationale: {data['completeness_rationale']}")
    for e in data["redundancy_flags"]:
        lines.append(
            f"redundancy: {e['new_requirement']} overlaps {e['overlaps_with']}: {e['rationale']}"
        )
    if data["degraded"]:
        lines.append("degraded: no model configured; completeness and redundancy skipped")
    return "\n".join(lines)


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    changed = []
    opts = {}
    i = 0
    while i < len(argv):
        tok = argv[i]
        name, eq, value = tok.partition("=")
        if name not in _FLAGS:
            return _usage_error(f"unknown argument: {tok}")
        if not eq:
            if i + 1 >= len(argv):
                return _usage_error(f"{name} requires a value")
            i += 1
            value = argv[i]
        if name == "--changed":
            changed.extend(value.split(","))
        else:
            opts[name] = value
        i += 1
    if not changed:
        return _usage_error("--changed is required")
    fmt = opts.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    repo_root = Path(opts["--repo-root"]) if "--repo-root" in opts else Path.cwd()

    report = assist(changed, repo_root, opts.get("--model"))
    if fmt == "json":
        print(json.dumps(report.to_dict(), default=str))
    else:
        print(_render_text(report))
    return 1 if report.halted else 0


if __name__ == "__main__":
    sys.exit(main())
