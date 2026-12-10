"""Spec reviewer: checks each acceptance criterion against what its test author sees.

Advisory only. Writes nothing but proposals under `.hotdocs/proposals/` (when
asked) and kept model verdicts under `.hotdocs/spec-check/`.
"""
from __future__ import annotations

import builtins
import copy
import hashlib
import importlib.util
import json
import keyword
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from datetime import datetime, timezone
from pathlib import Path

USAGE = (
    "usage: hotdocs spec check <target>... [--model=<model>] [--write-proposals] "
    "[--strict] [--fresh] [--format=json|text] [--repo-root=<dir>]"
)

GAP_KINDS = ("guess", "unstated_behavior", "contradiction")

PIPELINE_SENTENCE = (
    "The pipeline fixes the test framework (pytest), the test file's name and location, "
    "and how the test reaches the component's code: never report any of these as a gap."
)
CONTRADICTION_SENTENCE = (
    'A gap of kind "contradiction" is a criterion that no implementation conforming to '
    "the requirement and interface you see can pass as written."
)

_CODE = re.compile(r"`([^`\n]*)`")
_QUOTED = re.compile(r'"([^"\n]*)" *:')

_VALUE_OPTIONS = ("--model", "--format", "--repo-root")
_FLAG_OPTIONS = ("--write-proposals", "--strict", "--fresh")


@dataclass
class ReviewReport(Mapping):
    targets: list = field(default_factory=list)
    criteria_checked: list = field(default_factory=list)
    findings: list = field(default_factory=list)
    gaps: list = field(default_factory=list)
    writable: dict = field(default_factory=dict)
    lint_findings: list = field(default_factory=list)
    proposals: list = field(default_factory=list)
    cached: list = field(default_factory=list)
    degraded: bool = False

    def __getitem__(self, key):
        if key not in _REPORT_FIELDS:
            raise KeyError(key)
        return getattr(self, key)

    def __iter__(self):
        return iter(_REPORT_FIELDS)

    def __len__(self):
        return len(_REPORT_FIELDS)

    def to_dict(self) -> dict:
        return {name: copy.deepcopy(getattr(self, name)) for name in _REPORT_FIELDS}


_REPORT_FIELDS = tuple(f.name for f in fields(ReviewReport))


# --- dependency loading -----------------------------------------------------

def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(repo_root, slug: str, module: str):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    spec = importlib.util.spec_from_file_location(module, base / f"{module}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module] = mod
    spec.loader.exec_module(mod)
    return mod


def _get(obj, key, default=None):
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


# --- helpers ----------------------------------------------------------------

def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _finding(criterion_id, kind, token, message) -> dict:
    return {"criterion_id": criterion_id, "kind": kind, "token": token, "message": message}


def _code_tokens(text: str):
    for m in _CODE.finditer(text):
        token = m.group(1).strip().split("<", 1)[0]
        if token:
            yield m.start(), token


def _parse_object(text):
    text = text or ""
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        obj = json.loads(text[start:end + 1])
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _resolve(targets, root: Path):
    comps = root / "specs" / "components"
    named = set()
    crit_comp = {}
    for target in targets:
        slug = target[len("comp-"):]
        if target.startswith("comp-") and (comps / slug).is_dir():
            named.add(target)
            for path in (comps / slug / "acceptance").glob("AC-*.md"):
                crit_comp[path.stem] = target
            continue
        hits = [d for d in sorted(comps.glob("*")) if (d / "acceptance" / f"{target}.md").is_file()]
        if not hits:
            raise ValueError(f"unknown target id: {target}")
        component = "comp-" + hits[0].name
        named.add(component)
        crit_comp[target] = component
    return sorted(named), {c: crit_comp[c] for c in sorted(crit_comp)}


def _assets(root: Path, slug: str) -> list:
    path = root / "specs" / "components" / slug / "component.md"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    marks = [i for i, line in enumerate(lines) if line.strip() == "---"][:2]
    head = lines[marks[0] + 1:marks[1]] if len(marks) == 2 else []
    line = next((l for l in head if l.startswith("assets:")), "")
    if "[" not in line:
        return []
    inner = line.split("[", 1)[1].split("]", 1)[0]
    out = []
    for item in inner.split(","):
        item = item.strip()
        if ":" in item:
            out.append(item.split(":", 1)[1].strip())
    return out


def _asset_findings(root: Path, components) -> list:
    out = []
    for component in components:
        slug = component[len("comp-"):]
        for asset in _assets(root, slug):
            name = asset.rsplit("/", 1)[-1]
            rel = f"specs/components/{slug}/interface/assets/{name}.md"
            if not (root / rel).exists():
                out.append(_finding(component, "asset_interface_missing", asset,
                                    f"`{asset}` has no interface file {rel}"))
    return out


def _step_tokens(criterion_text: str) -> list:
    tokens = []
    in_block = False
    step = None
    for line in (criterion_text or "").splitlines():
        stripped = line.strip()
        if not in_block:
            in_block = stripped == "```gherkin"
            continue
        if stripped.startswith("```"):
            break
        words = line.split()
        first = words[0] if words else ""
        if first in ("Given", "When", "Then"):
            step = first
        if step in ("When", "Then"):
            tokens.extend(token for _, token in _code_tokens(line))
    return tokens


def _invisible(criterion_id: str, bundle) -> list:
    deps = _get(bundle, "dependency_interfaces") or {}
    visible = "".join(
        [_get(bundle, "requirement_text") or "", _get(bundle, "interface") or "",
         _get(bundle, "glossary") or ""] + [v or "" for v in deps.values()]
    )
    out = []
    seen = set()
    for token in _step_tokens(_get(bundle, "criterion_text")):
        if token in seen:
            continue
        seen.add(token)
        if token not in visible:
            out.append(_finding(criterion_id, "invisible_reference", token,
                                f"`{token}` appears in {criterion_id} but not in what its test author sees"))
    return out


def _file_facts(text: str) -> list:
    facts = []
    offset = 0
    fence = False
    for line in text.splitlines(keepends=True):
        if line.strip().startswith("```"):
            fence = not fence
        elif fence:
            facts.extend((offset + m.start(), m.group(1)) for m in _QUOTED.finditer(line))
        facts.extend((offset + pos, token) for pos, token in _code_tokens(line))
        offset += len(line)
    facts.sort(key=lambda item: item[0])
    return [fact for _, fact in facts]


def _uncovered(root: Path, components) -> list:
    out = []
    names = set(dir(builtins))
    for component in components:
        base = root / "specs" / "components" / component[len("comp-"):]
        files = list((base / "interface" / "data").rglob("*.md")) + list((base / "interface" / "assets").rglob("*.md"))
        files.sort(key=lambda p: p.relative_to(root).as_posix())
        criteria = [p.read_text(encoding="utf-8") for p in sorted((base / "acceptance").glob("*.md"))]
        seen = set()
        for path in files:
            for fact in _file_facts(path.read_text(encoding="utf-8")):
                if fact in seen or keyword.iskeyword(fact) or fact in names:
                    continue
                seen.add(fact)
                if not any(fact in text for text in criteria):
                    out.append(_finding(component, "uncovered", fact,
                                        f"`{fact}` is in {component}'s interface but no criterion names it"))
    return out


def _prompt(bundle) -> str:
    criterion_id = _get(bundle, "criterion_id")
    deps = _get(bundle, "dependency_interfaces") or {}
    dep_text = "\n\n".join(f"### {name}\n{text}" for name, text in deps.items())
    task = "\n".join([
        f"As the author of {criterion_id}'s test, decide whether you could write that test from "
        "the material above alone. Report as a gap every fact the test needs that you would have "
        'to guess (kind "guess"), every behavior the criterion checks that no requirement or '
        'interface text above states (kind "unstated_behavior"), and every contradiction (kind '
        '"contradiction"). For each gap give what is missing, the spec text that would close it, '
        "and the spec file, relative to the repository root, where that text belongs.",
        PIPELINE_SENTENCE,
        CONTRADICTION_SENTENCE,
        "Reply with exactly one JSON object, and nothing else:",
        '{"writable": <bool>, "gaps": [{"kind": "guess" | "unstated_behavior" | "contradiction", '
        '"missing": "<text>", "proposed_text": "<text>", "target_file": "<path>"}]}',
    ])
    return "\n\n".join([
        f"You are the author of the test for acceptance criterion {criterion_id} of component "
        f"{_get(bundle, 'component_id')}. You see exactly the material below and nothing else: "
        "no other criterion, no other requirement, no constraints, no decision record, no code.",
        f"## Criterion {criterion_id}\n{_get(bundle, 'criterion_text')}",
        f"## Covered requirement {_get(bundle, 'covers')}\n{_get(bundle, 'requirement_text')}",
        f"## Interface\n{_get(bundle, 'interface')}",
        f"## Dependency interfaces\n{dep_text}",
        f"## Glossary\n{_get(bundle, 'glossary')}",
        f"## Testing guidance\n{_get(bundle, 'testing', '')}",
        f"## Your task\n{task}",
    ])


def _take_gaps(criterion_id: str, obj: dict):
    gaps = obj.get("gaps")
    out = []
    for gap in gaps if isinstance(gaps, list) else []:
        if isinstance(gap, dict) and gap.get("kind") in GAP_KINDS:
            out.append({
                "criterion_id": criterion_id,
                "kind": gap["kind"],
                "missing": gap.get("missing", ""),
                "proposed_text": gap.get("proposed_text", ""),
                "target_file": gap.get("target_file", ""),
            })
    return out


def _unparseable(criterion_id: str) -> dict:
    return _finding(criterion_id, "model_unparseable", "", "reply was not the JSON object asked for")


def _judge(complete, model, llm_backend):
    def judge(term, local_text, glossary_text):
        prompt = "\n\n".join([
            "Decide whether a component's local definition of a term conflicts with the "
            "glossary's definition of it.",
            f"Term: {term}",
            f"Local definition:\n{local_text}",
            f"Glossary:\n{glossary_text}",
            'Reply with exactly one JSON object: {"conflicts": <bool>, "rationale": "<text>"}',
        ])
        response = complete(prompt, model, backend=llm_backend)
        if _get(response, "model_call_error"):
            return None
        obj = _parse_object(_get(response, "text"))
        if obj is None or not isinstance(obj.get("conflicts"), bool) or not isinstance(obj.get("rationale"), str):
            return None
        return obj["conflicts"], obj["rationale"]

    return judge


# --- public API -------------------------------------------------------------

def glossary_judge(model: str, llm_backend=None):
    """Return spec-linter's judge(term, local_text, glossary_text) backed by one model call."""
    return _judge(_load(_tool_root(), "llm-endpoint", "llm_endpoint").complete, model, llm_backend)


def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False,
          fresh=False) -> ReviewReport:
    """Check each criterion of the targets against what its test author sees."""
    root = Path(repo_root)
    components, crit_comp = _resolve(targets, root)
    report = ReviewReport(targets=list(targets), degraded=model is None)

    asset_findings = _asset_findings(root, components)

    complete = None
    judge = None
    if model is not None:
        complete = _load(root, "llm-endpoint", "llm_endpoint").complete
        judge = _judge(complete, model, llm_backend)

    linter = _load(root, "spec-linter", "spec_linter")
    paths = [root / "specs" / "components" / c[len("comp-"):] for c in components]
    lint_report = linter.lint(paths, root, judge=judge)
    report.lint_findings = [
        {k: _get(f, k) for k in ("rule_id", "severity", "file", "line", "message", "rationale")}
        for f in (_get(lint_report, "findings") or [])
    ]
    if any(f["severity"] == "fail" for f in report.lint_findings):
        report.findings = asset_findings
        return report

    assembler = _load(root, "spec-bundle-assembler", "spec_bundle_assembler")
    report.criteria_checked = list(crit_comp)
    findings = []
    stopped = False
    for criterion_id, component in crit_comp.items():
        report.writable[criterion_id] = None
        try:
            bundle = assembler.assemble_criterion(component, criterion_id, root)
        except Exception as exc:
            findings.append(_finding(criterion_id, "bundle_unavailable", "",
                                     f"{criterion_id}: its bundle cannot be built: {exc}"))
            continue
        findings.extend(_invisible(criterion_id, bundle))
        if complete is None or stopped:
            continue
        prompt = _prompt(bundle)
        key = "sha256:" + _sha(f"{model}\n{prompt}")
        kept_path = root / ".hotdocs" / "spec-check" / f"{criterion_id}.json"
        if not fresh:
            kept = _read_json(kept_path)
            if isinstance(kept, dict) and kept.get("key") == key:
                report.cached.append(criterion_id)
                if isinstance(kept.get("writable"), bool):
                    report.writable[criterion_id] = kept["writable"]
                    report.gaps.extend(_take_gaps(criterion_id, kept))
                else:
                    findings.append(_unparseable(criterion_id))
                continue
        response = complete(prompt, model, backend=llm_backend)
        error = _get(response, "model_call_error")
        if error:
            findings.append(_finding(
                criterion_id, "model_call_error", "",
                f"the model could not be called ({_get(error, 'category')}): {_get(error, 'message')}"))
            stopped = True
            continue
        obj = _parse_object(_get(response, "text"))
        if obj is None or not isinstance(obj.get("writable"), bool):
            findings.append(_unparseable(criterion_id))
            continue
        gaps = _take_gaps(criterion_id, obj)
        report.writable[criterion_id] = obj["writable"]
        report.gaps.extend(gaps)
        kept_path.parent.mkdir(parents=True, exist_ok=True)
        kept_path.write_text(json.dumps({
            "key": key,
            "prompt_sha256": _sha(prompt),
            "model": model,
            "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "writable": obj["writable"],
            "gaps": [{k: v for k, v in g.items() if k != "criterion_id"} for g in gaps],
        }, indent=2) + "\n", encoding="utf-8")

    report.findings = asset_findings + findings + _uncovered(root, components)

    if write_proposals:
        for criterion_id in report.criteria_checked:
            gaps = [g for g in report.gaps if g["criterion_id"] == criterion_id]
            if not gaps:
                continue
            lines = [f"# Proposals for {criterion_id}"]
            for gap in gaps:
                lines += ["", f"- kind: {gap['kind']}", f"  missing: {gap['missing']}",
                          f"  target_file: {gap['target_file']}",
                          f"  proposed_text: {gap['proposed_text']}"]
            rel = f".hotdocs/proposals/{criterion_id}.md"
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text("\n".join(lines) + "\n", encoding="utf-8")
            report.proposals.append(rel)
    return report


def open_contradictions(component_id: str, repo_root) -> list:
    """Return the contradiction gaps kept verdicts record for the component's criteria as they now read."""
    root = Path(repo_root)
    assembler = _load(root, "spec-bundle-assembler", "spec_bundle_assembler")
    acceptance = root / "specs" / "components" / component_id[len("comp-"):] / "acceptance"
    out = []
    for path in sorted(acceptance.glob("AC-*.md")):
        criterion_id = path.stem
        try:
            bundle = assembler.assemble_criterion(component_id, criterion_id, root)
        except Exception:
            continue
        kept = _read_json(root / ".hotdocs" / "spec-check" / f"{criterion_id}.json")
        if not isinstance(kept, dict) or kept.get("prompt_sha256") != _sha(_prompt(bundle)):
            continue
        gaps = kept.get("gaps")
        for gap in gaps if isinstance(gaps, list) else []:
            if isinstance(gap, dict) and gap.get("kind") == "contradiction":
                out.append({"criterion_id": criterion_id, "missing": gap.get("missing", "")})
    return out


# --- CLI --------------------------------------------------------------------

def _usage(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    opts = {"--model": None, "--format": "text", "--repo-root": "."}
    flags = set()
    targets = []
    i = 0
    while i < len(args):
        token = args[i]
        i += 1
        name, eq, value = token.partition("=")
        if name in _VALUE_OPTIONS:
            if not eq:
                if i >= len(args):
                    return _usage(f"{name} needs a value")
                value = args[i]
                i += 1
            opts[name] = value
        elif token in _FLAG_OPTIONS:
            flags.add(token)
        elif token.startswith("-"):
            return _usage(f"unknown argument: {token}")
        else:
            targets.append(token)
    if opts["--format"] not in ("json", "text"):
        return _usage(f"--format must be json or text, not {opts['--format']}")
    if not targets:
        return _usage("at least one <target> is required")
    try:
        report = check(targets, Path(opts["--repo-root"]), opts["--model"],
                       write_proposals="--write-proposals" in flags, fresh="--fresh" in flags)
    except ValueError as exc:
        return _usage(str(exc))

    if opts["--format"] == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        for f in report.lint_findings:
            if f["severity"] == "fail":
                print(f"{f['file']}:{f['line']}: {f['rule_id']}: {f['message']}")
        for f in report.findings:
            print(f"{f['criterion_id']}: {f['kind']}: {f['message']}")
        for g in report.gaps:
            print(f"{g['criterion_id']}: {g['kind']}: {g['missing']}")
            print(f"  propose: {g['proposed_text']} (in {g['target_file']})")
        print(f"{len(report.criteria_checked)} criteria checked, {len(report.findings)} findings, "
              f"{len(report.gaps)} gaps")

    failed = any(f["severity"] == "fail" for f in report.lint_findings) or any(
        f["kind"] in ("bundle_unavailable", "model_call_error") for f in report.findings)
    if "--strict" in flags and (report.findings or report.gaps):
        failed = True
    return 1 if failed else 0
