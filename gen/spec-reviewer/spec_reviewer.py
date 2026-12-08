"""Spec Reviewer: checks each acceptance criterion against what its test
author will actually see, and reports gaps. Advisory only."""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

USAGE = (
    "usage: hotdocs spec check <target>... [--model=<model>] [--write-proposals] "
    "[--strict] [--format=json|text] [--repo-root=<dir>]"
)

FRAMEWORK_SENTENCE = (
    "The pipeline fixes the test framework (pytest), the test file's name and "
    "location, and how the test reaches the component's code: never report any "
    "of these as a gap."
)

GAP_KINDS = ("guess", "unstated_behavior")
UNPARSEABLE_MESSAGE = "reply was not the JSON object asked for"
_SPAN = re.compile(r"`([^`]*)`")


@dataclass
class ReviewReport:
    targets: list = field(default_factory=list)
    criteria_checked: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    writable: dict = field(default_factory=dict)
    lint_findings: list = field(default_factory=list)
    proposals: list = field(default_factory=list)
    degraded: bool = False

    def __getitem__(self, key):
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def to_dict(self) -> dict:
        return dataclasses.asdict(self)


# ---------------------------------------------------------------- helpers


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _tool_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "gen":
            return parent.parent
    return here.parent.parent


def _load(repo_root, slug: str, module: str):
    base = Path(repo_root) / "gen" / slug if repo_root is not None else None
    if base is None or not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{module}.py"
    spec = importlib.util.spec_from_file_location(module, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module] = mod
    spec.loader.exec_module(mod)
    return mod


def _json_object(text):
    if not isinstance(text, str):
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        obj = json.loads(text[start:end + 1])
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    return obj


# ---------------------------------------------------------------- judge


def _judge_for(model, llm_backend, repo_root):
    endpoint = _load(repo_root, "llm-endpoint", "llm_endpoint")
    complete = endpoint.complete

    def judge(term, local_text, glossary_text):
        prompt = (
            "You judge whether a component's local definition of a term "
            "conflicts with the glossary's definition of it.\n\n"
            f"Term: {term}\n\n"
            f"Local text:\n{local_text}\n\n"
            f"Glossary text:\n{glossary_text}\n\n"
            'Reply with one JSON object: {"conflicts": <bool>, "rationale": "<text>"}'
        )
        response = complete(prompt, model, backend=llm_backend)
        if _get(response, "model_call_error"):
            return None
        obj = _json_object(_get(response, "text"))
        if obj is None:
            return None
        conflicts = obj.get("conflicts")
        rationale = obj.get("rationale")
        if not isinstance(conflicts, bool) or not isinstance(rationale, str):
            return None
        return (conflicts, rationale)

    return judge


def glossary_judge(model: str, llm_backend=None):
    return _judge_for(model, llm_backend, None)


# ---------------------------------------------------------------- targets


def _resolve_targets(targets, repo_root: Path):
    comps_dir = repo_root / "specs" / "components"
    criteria = {}
    components = set()
    for target in targets:
        if target.startswith("comp-") and (comps_dir / target[5:]).is_dir():
            slug = target[5:]
            components.add(target)
            for f in sorted((comps_dir / slug / "acceptance").glob("AC-*.md")):
                criteria[f.stem] = target
            continue
        hits = sorted(comps_dir.glob(f"*/acceptance/{target}.md"))
        if not hits:
            raise ValueError(f"unknown target id: {target}")
        comp_id = "comp-" + hits[0].parent.parent.name
        components.add(comp_id)
        criteria[target] = comp_id
    return dict(sorted(criteria.items())), sorted(components)


# ---------------------------------------------------------------- assets


def _assets(component_md: Path):
    if not component_md.is_file():
        return []
    lines = component_md.read_text(encoding="utf-8").splitlines()
    marks = [i for i, line in enumerate(lines) if line.strip() == "---"]
    if len(marks) < 2:
        return []
    for line in lines[marks[0] + 1:marks[1]]:
        if line.startswith("assets:"):
            start = line.find("[")
            if start < 0:
                return []
            end = line.find("]", start + 1)
            inner = line[start + 1:end] if end >= 0 else line[start + 1:]
            out = []
            for item in inner.split(","):
                item = item.strip()
                if ":" not in item:
                    continue
                kind, path = item.split(":", 1)
                out.append((kind.strip(), path.strip()))
            return out
    return []


def _asset_findings(components, repo_root: Path):
    findings = []
    for comp_id in components:
        slug = comp_id[5:]
        comp_dir = repo_root / "specs" / "components" / slug
        for _kind, path in _assets(comp_dir / "component.md"):
            name = path.rsplit("/", 1)[-1]
            iface = comp_dir / "interface" / "assets" / f"{name}.md"
            if not iface.exists():
                findings.append({
                    "criterion_id": comp_id,
                    "kind": "asset_interface_missing",
                    "token": path,
                    "message": (
                        f"`{path}` has no interface file "
                        f"specs/components/{slug}/interface/assets/{name}.md"
                    ),
                })
    return findings


# ---------------------------------------------------------------- tokens


def _step_tokens(criterion_text: str):
    lines = (criterion_text or "").splitlines()
    block = []
    inside = False
    for line in lines:
        stripped = line.strip()
        if not inside:
            if stripped.startswith("```gherkin"):
                inside = True
            continue
        if stripped.startswith("```"):
            break
        block.append(line)
    tokens = []
    current = None
    for line in block:
        words = line.split()
        if words and words[0] in ("Given", "When", "Then"):
            current = words[0]
        if current not in ("When", "Then"):
            continue
        for match in _SPAN.finditer(line):
            token = match.group(1).strip()
            if "<" in token:
                token = token.split("<", 1)[0]
            if token and token not in tokens:
                tokens.append(token)
    return tokens


def _visible_text(bundle) -> str:
    parts = [
        _get(bundle, "requirement_text") or "",
        _get(bundle, "interface") or "",
        _get(bundle, "glossary") or "",
    ]
    deps = _get(bundle, "dependency_interfaces") or {}
    parts.extend(str(v) for v in deps.values())
    return "\n".join(parts)


# ---------------------------------------------------------------- model


def _criterion_prompt(bundle) -> str:
    deps = _get(bundle, "dependency_interfaces") or {}
    dep_text = "\n\n".join(f"### {k}\n{v}" for k, v in deps.items())
    return (
        "You are the author of the executable test for one acceptance "
        "criterion. You see only the material below and cannot ask for more.\n\n"
        f"## Criterion {_get(bundle, 'criterion_id')} "
        f"(component {_get(bundle, 'component_id')}, covers {_get(bundle, 'covers')})\n"
        f"{_get(bundle, 'criterion_text') or ''}\n\n"
        f"## Covered requirement\n{_get(bundle, 'requirement_text') or ''}\n\n"
        f"## Interface\n{_get(bundle, 'interface') or ''}\n\n"
        f"## Dependency interfaces\n{dep_text}\n\n"
        f"## Glossary\n{_get(bundle, 'glossary') or ''}\n\n"
        f"## Testing guidance\n{_get(bundle, 'testing') or ''}\n\n"
        "As this test's author, report every fact you would have to guess, "
        "and every behavior the criterion checks that no requirement or "
        "interface text states.\n"
        f"{FRAMEWORK_SENTENCE}\n"
        "Reply with one JSON object:\n"
        '{"writable": <bool>,\n'
        ' "gaps": [{"kind": "guess" | "unstated_behavior", "missing": "<text>",\n'
        '           "proposed_text": "<text>", "target_file": "<path>"}]}\n'
    )


# ---------------------------------------------------------------- check


def check(targets: list, repo_root: Path, model: str | None = None, *,
          llm_backend=None, write_proposals: bool = False) -> ReviewReport:
    repo_root = Path(repo_root)
    criteria, components = _resolve_targets(targets, repo_root)
    report = ReviewReport(targets=list(targets), degraded=model is None)
    report.findings.extend(_asset_findings(components, repo_root))

    linter = _load(repo_root, "spec-linter", "spec_linter")
    judge = _judge_for(model, llm_backend, repo_root) if model else None
    paths = [repo_root / "specs" / "components" / c[5:] for c in components]
    lint_report = linter.lint(paths, repo_root, judge=judge)
    for f in _get(lint_report, "findings") or []:
        report.lint_findings.append({
            "rule_id": _get(f, "rule_id"),
            "severity": _get(f, "severity"),
            "file": _get(f, "file"),
            "line": _get(f, "line"),
            "message": _get(f, "message"),
            "rationale": _get(f, "rationale"),
        })
    if any(f["severity"] == "fail" for f in report.lint_findings):
        return report

    assembler = _load(repo_root, "spec-bundle-assembler", "spec_bundle_assembler")
    complete = None
    if model:
        complete = _load(repo_root, "llm-endpoint", "llm_endpoint").complete

    report.criteria_checked = list(criteria)
    for cid, comp_id in criteria.items():
        report.writable[cid] = None
        try:
            bundle = assembler.assemble_criterion(comp_id, cid, repo_root)
        except Exception as exc:  # noqa: BLE001 - R-REVIEW-009
            report.findings.append({
                "criterion_id": cid,
                "kind": "bundle_unavailable",
                "token": "",
                "message": f"{cid}: its bundle cannot be built: {exc}",
            })
            continue

        visible = _visible_text(bundle)
        for token in _step_tokens(_get(bundle, "criterion_text")):
            if token not in visible:
                report.findings.append({
                    "criterion_id": cid,
                    "kind": "invisible_reference",
                    "token": token,
                    "message": (
                        f"`{token}` appears in {cid} but not in what its "
                        "test author sees"
                    ),
                })

        if complete is None:
            continue
        response = complete(_criterion_prompt(bundle), model, backend=llm_backend)
        error = _get(response, "model_call_error")
        obj = None if error else _json_object(_get(response, "text"))
        if obj is None or not isinstance(obj.get("writable"), bool):
            report.findings.append({
                "criterion_id": cid,
                "kind": "model_unparseable",
                "token": "",
                "message": _get(error, "message") if error else UNPARSEABLE_MESSAGE,
            })
            continue
        report.writable[cid] = obj["writable"]
        for gap in obj.get("gaps") or []:
            if not isinstance(gap, dict) or gap.get("kind") not in GAP_KINDS:
                continue
            report.gaps.append({
                "criterion_id": cid,
                "kind": gap["kind"],
                "missing": gap.get("missing", ""),
                "proposed_text": gap.get("proposed_text", ""),
                "target_file": gap.get("target_file", ""),
            })

    if write_proposals and report.gaps:
        by_criterion = {}
        for gap in report.gaps:
            by_criterion.setdefault(gap["criterion_id"], []).append(gap)
        out_dir = repo_root / ".hotdocs" / "proposals"
        out_dir.mkdir(parents=True, exist_ok=True)
        for cid, gaps in by_criterion.items():
            lines = [f"# Proposals for {cid}"]
            for gap in gaps:
                lines += [
                    "",
                    f"- kind: {gap['kind']}",
                    f"  missing: {gap['missing']}",
                    f"  target_file: {gap['target_file']}",
                    f"  proposed_text: {gap['proposed_text']}",
                ]
            (out_dir / f"{cid}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
            report.proposals.append(f".hotdocs/proposals/{cid}.md")
    return report


# ---------------------------------------------------------------- CLI


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    targets = []
    opts = {"--model": None, "--format": "text", "--repo-root": None}
    write_proposals = False
    strict = False
    i = 0
    while i < len(argv):
        token = argv[i]
        i += 1
        if not token.startswith("-"):
            targets.append(token)
            continue
        name, eq, value = token.partition("=")
        if name in opts:
            if not eq:
                if i >= len(argv):
                    return _usage_error(f"{name} needs a value")
                value = argv[i]
                i += 1
            opts[name] = value
        elif token == "--write-proposals":
            write_proposals = True
        elif token == "--strict":
            strict = True
        else:
            return _usage_error(f"unknown argument: {token}")
    if opts["--format"] not in ("json", "text"):
        return _usage_error(f"invalid --format: {opts['--format']}")
    if not targets:
        return _usage_error("missing required argument: <target>")

    repo_root = Path(opts["--repo-root"]) if opts["--repo-root"] else Path.cwd()
    try:
        report = check(targets, repo_root, opts["--model"],
                       write_proposals=write_proposals)
    except ValueError as exc:
        return _usage_error(str(exc))

    if opts["--format"] == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        for f in report.findings:
            print(f"{f['criterion_id']}: {f['kind']}: {f['message']}")
        for g in report.gaps:
            print(f"{g['criterion_id']}: {g['kind']}: {g['missing']}")
            print(f"  propose: {g['proposed_text']} (in {g['target_file']})")
        print(f"{len(report.criteria_checked)} criteria checked, "
              f"{len(report.findings)} findings, {len(report.gaps)} gaps")

    if any(f["severity"] == "fail" for f in report.lint_findings):
        return 1
    if any(f["kind"] == "bundle_unavailable" for f in report.findings):
        return 1
    if strict and (report.findings or report.gaps):
        return 1
    return 0
