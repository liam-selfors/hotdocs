"""spec-linter: mechanically validates a spec corpus before anything downstream runs."""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

USAGE = "usage: hotdocs lint [<path>...] [--format=json|text] [--strict] [--repo-root=<dir>]"

_RFC_RE = re.compile(r"\b(MUST|SHALL|SHOULD|MAY|REQUIRED|RECOMMENDED|OPTIONAL)\b")
_REQ_RE = r"R-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3,}[a-z]?"
_GUAR_RE = r"G-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{3,}[a-z]?"
_NAME_RE = r"[a-z][a-z0-9-]*"
_SHARED_NAME_RE = r"[a-z][a-z0-9]*(-[a-z0-9]+)*"
_FENCE_RE = re.compile(r"(`{3,}|~{3,})\s*python shared=(.*)")
_FM_TYPES = ("component-root", "product", "architecture", "var", "decision")
_LIST_FIELDS = ("depends_on", "realizes", "uses_var", "depends_on_guarantees", "builds_on")
_ASSET_SECTIONS = (
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
)


# ---------------------------------------------------------------- loading


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load(repo_root, slug, name):
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    pkg = base / name / "__init__.py"
    if pkg.is_file():
        spec = importlib.util.spec_from_file_location(
            name, pkg, submodule_search_locations=[str(pkg.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, base / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


load_corpus = _load(_tool_root(), "corpus-loader", "corpus_loader").load_corpus


# ---------------------------------------------------------------- report


@dataclass
class Finding:
    rule_id: str
    severity: str
    file: str
    line: int
    message: str
    rationale: str | None = None

    def to_json(self) -> dict:
        out = {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "file": self.file,
            "line": self.line,
            "message": self.message,
        }
        if self.rationale is not None:
            out["rationale"] = self.rationale
        return out


@dataclass
class LintReport:
    findings: list = field(default_factory=list)
    strict: bool = field(default=False, repr=False)

    @property
    def hard_failures(self) -> int:
        counted = ("fail", "warn") if self.strict else ("fail",)
        return sum(f.severity in counted for f in self.findings)

    @property
    def warnings(self) -> int:
        return sum(f.severity == "warn" for f in self.findings)

    @property
    def skipped(self) -> int:
        return sum(f.severity == "skipped" for f in self.findings)

    def to_json(self) -> dict:
        return {
            "findings": [f.to_json() for f in self.findings],
            "summary": {
                "hard_failures": self.hard_failures,
                "warnings": self.warnings,
                "skipped": self.skipped,
            },
        }


def _f(rule, file, line, message, severity="fail", rationale=None):
    return Finding(rule, severity, file, line, message, rationale)


# ---------------------------------------------------------------- text helpers


def _list(value):
    return value if isinstance(value, list) else []


def _fm_end(lines):
    if lines and lines[0].strip() == "---":
        return next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    return None


def _has_fm(text):
    return _fm_end(text.splitlines()) is not None


def _key_line(text, key):
    lines = text.splitlines()
    end = _fm_end(lines) or 0
    return next((i + 1 for i in range(1, end) if lines[i].startswith(key + ":")), 1)


def _section(text, name):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == f"## {name}":
            body = []
            for j in range(i + 1, len(lines)):
                if lines[j].startswith("## "):
                    break
                body.append((j + 1, lines[j]))
            return i + 1, body
    return None


def _entries(body):
    entries = []
    for ln, line in body:
        m = re.match(r"- \*\*(.+?)\*\*(.*)", line)
        if m:
            entries.append([ln, m.group(1), [m.group(2)]])
        elif entries:
            entries[-1][2].append(line)
    return [
        (ln, term, re.sub(r"^[\s—-]+", "", "\n".join(parts)).strip())
        for ln, term, parts in entries
    ]


def _overlap(local, glossary):
    lt = Counter(re.findall(r"\w+", local.lower()))
    gt = Counter(re.findall(r"\w+", glossary.lower()))
    return sum((lt & gt).values()) / max(sum(gt.values()), 1)


def _cycles(pairs):
    seen = set()
    groups = []
    for s, _ in pairs:
        if s in seen:
            continue
        members = sorted({s} | {t for a, t in pairs if a == s})
        seen.update(members)
        groups.append(members)
    return groups


def _section_problem(lines, name):
    idx = next((i for i, l in enumerate(lines) if l.strip() == f"## {name}"), None)
    if idx is None:
        return f"definition lacks section '{name}'"
    rest = lines[idx + 1:]
    end = next((i for i, l in enumerate(rest) if l.startswith("## ")), len(rest))
    if not "".join(rest[:end]).strip():
        return f"definition has empty section '{name}'"
    return None


# ---------------------------------------------------------------- context


class _Ctx:
    def __init__(self, repo_root, corpus, queries, judge):
        self.root = repo_root
        self.corpus = corpus
        self.queries = queries
        self.judge = judge
        self.con = _get(corpus, "graph")
        self._texts = {}
        comp_dir = repo_root / "specs" / "components"
        self.active = set()
        self.orphans = []
        for d in sorted(p for p in comp_dir.glob("*") if p.is_dir()):
            if (d / "component.md").is_file():
                self.active.add(d.name)
            elif any(f.is_file() for f in d.rglob("*")):
                self.orphans.append(d)
        self.docs = [d for d in _get(corpus, "docs") if self._active_rel(_get(d, "rel_path"))]
        self.components = {
            name: comp
            for name, comp in _get(corpus, "components").items()
            if name in self.active and _get(comp, "root") is not None
        }
        self.by_cid = {}
        self.name_cid = {}
        self.deps = {}
        for name, comp in self.components.items():
            root = _get(comp, "root")
            cid = _get(root, "doc_id")
            self.by_cid[cid] = name
            self.name_cid[name] = cid
            self.deps[cid] = _list(self.fm(root).get("depends_on"))
        self.acc = {}
        for doc in self.of_type("component-acceptance"):
            name = _get(doc, "rel_path").split("/")[2]
            self.acc[(self.name_cid.get(name), _get(doc, "doc_id"))] = doc

    def _active_rel(self, rel):
        parts = rel.split("/")
        return parts[:2] != ["specs", "components"] or parts[2] in self.active

    def of_type(self, doc_type):
        return [d for d in self.docs if _get(d, "doc_type") == doc_type]

    def fm(self, doc):
        return _get(doc, "frontmatter") or {}

    def text(self, doc):
        rel = _get(doc, "rel_path")
        if rel not in self._texts:
            self._texts[rel] = (self.root / rel).read_text(encoding="utf-8")
        return self._texts[rel]

    def query(self, name):
        return self.con.execute(self.queries[name]).fetchall()

    def roots(self):
        for name in sorted(self.components):
            root = _get(self.components[name], "root")
            yield name, root, self.fm(root), _get(root, "rel_path"), self.text(root)

    def cid_loc(self, cid, key):
        root = _get(self.components[self.by_cid[cid]], "root")
        return _get(root, "rel_path"), _key_line(self.text(root), key)

    def adapter(self, dirname, filename):
        return (self.root / "gen" / dirname / filename).is_file() or (
            _tool_root() / "gen" / dirname / filename
        ).is_file()

    def reach(self, start):
        seen = set()
        stack = list(self.deps.get(start, []))
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack.extend(self.deps.get(n, []))
        return seen

    def covers_loc(self, src, owner):
        doc = self.acc.get((owner, src))
        if doc is not None:
            lines = self.text(doc).splitlines()
            line = next((i for i, l in enumerate(lines, 1) if "Covers:" in l), 1)
            return _get(doc, "rel_path"), line
        for doc in self.of_type("product"):
            lines = self.text(doc).splitlines()
            for i, l in enumerate(lines):
                m = re.match(r"###\s+([\w-]+)", l)
                if m and m.group(1) == src:
                    j = next((k for k in range(i + 1, len(lines)) if lines[k].strip()), i)
                    return _get(doc, "rel_path"), j + 1
        return None


# ---------------------------------------------------------------- rules


def _rule_001(c):
    out = []
    for doc in c.docs:
        if _get(doc, "doc_type") not in _FM_TYPES:
            continue
        fm = c.fm(doc)
        rel = _get(doc, "rel_path")
        text = c.text(doc)
        for key in ("id", "title", "status", "owners"):
            if key not in fm:
                out.append(_f("R-LINT-001", rel, 1, f"frontmatter lacks required field '{key}'"))
        if "status" in fm and fm["status"] not in ("draft", "ratified", "deprecated"):
            out.append(_f("R-LINT-001", rel, _key_line(text, "status"),
                          f"status '{fm['status']}' is not draft, ratified or deprecated"))
        for key in _LIST_FIELDS:
            if key in fm and not isinstance(fm[key], list):
                out.append(_f("R-LINT-001", rel, _key_line(text, key),
                              f"frontmatter field '{key}' must be a list"))
        if "sealed" in fm and not isinstance(fm["sealed"], bool):
            out.append(_f("R-LINT-001", rel, _key_line(text, "sealed"),
                          "frontmatter field 'sealed' must be a boolean"))
    return out


def _rule_002(c):
    out = []
    for doc in c.docs:
        fm = c.fm(doc)
        if _get(doc, "doc_type") not in _FM_TYPES or fm.get("status") != "ratified":
            continue
        rel = _get(doc, "rel_path")
        text = c.text(doc)
        sec = _section(text, "Open questions")
        if sec and any(l.strip() for _, l in sec[1]):
            out.append(_f("R-LINT-002", rel, sec[0],
                          "status is ratified but Open questions is not empty"))
        if not fm.get("last_ratified_commit"):
            out.append(_f("R-LINT-002", rel, _key_line(text, "status"),
                          "status is ratified but last_ratified_commit is missing"))
    return out


def _rule_003(c):
    out = []
    deprecated = {row[0]: row[1] for row in c.query("deprecated_status")}
    for source, edge_type, target in c.query("reference_edges"):
        if edge_type == "depends_on" and ":" in target:
            continue
        state = deprecated.get(target)
        if state is None:
            rel, line = c.cid_loc(source, edge_type)
            out.append(_f("R-LINT-003", rel, line,
                          f"{edge_type} references '{target}', which does not exist"))
        elif state:
            rel, line = c.cid_loc(source, edge_type)
            out.append(_f("R-LINT-003", rel, line,
                          f"{edge_type} references '{target}', which is deprecated"))
    id_index = _get(c.corpus, "id_index")
    for doc in c.of_type("architecture"):
        text = c.text(doc)
        for target in _list(c.fm(doc).get("depends_on")):
            found = id_index.get(target)
            if found is None:
                out.append(_f("R-LINT-003", _get(doc, "rel_path"), _key_line(text, "depends_on"),
                              f"depends_on references '{target}', which does not exist"))
            elif c.fm(found).get("status") == "deprecated":
                out.append(_f("R-LINT-003", _get(doc, "rel_path"), _key_line(text, "depends_on"),
                              f"depends_on references '{target}', which is deprecated"))
    return out


def _rule_004(c):
    out = []
    for members in _cycles(c.query("dependency_cycles")):
        rel, line = c.cid_loc(members[0], "depends_on")
        out.append(_f("R-LINT-004", rel, line, "depends_on cycle among " + ", ".join(members)))
    arch = {_get(d, "doc_id"): d for d in c.of_type("architecture")}
    graph = {a: [t for t in _list(c.fm(d).get("depends_on")) if t in arch] for a, d in arch.items()}
    reach = {}
    for a in arch:
        seen = set()
        stack = list(graph[a])
        while stack:
            n = stack.pop()
            if n not in seen:
                seen.add(n)
                stack.extend(graph[n])
        reach[a] = seen
    pairs = [(a, b) for a in sorted(arch) for b in sorted(reach[a]) if a in reach[b]]
    for members in _cycles(pairs):
        doc = arch[members[0]]
        out.append(_f("R-LINT-004", _get(doc, "rel_path"), _key_line(c.text(doc), "depends_on"),
                      "depends_on cycle among " + ", ".join(members)))
    return out


def _rule_005_006(c):
    out = []
    for _, _, fm, rel, text in c.roots():
        sealed = fm.get("sealed") is True
        if sealed and not fm.get("source_path"):
            out.append(_f("R-LINT-005", rel, _key_line(text, "sealed"),
                          "sealed: true requires a source_path"))
        if fm.get("source_path") and not sealed:
            out.append(_f("R-LINT-005", rel, _key_line(text, "source_path"),
                          "source_path requires sealed: true"))
        if not sealed and not _list(fm.get("realizes")):
            out.append(_f("R-LINT-006", rel, _key_line(text, "realizes"),
                          "component is not sealed and realizes no capability"))
    return out


def _unit_ids(c, rule, parts, pattern, label):
    out = []
    seen = set()
    for name in sorted(c.components):
        folder = c.root.joinpath("specs", "components", name, *parts)
        for f in sorted(folder.glob("*.md")):
            if f.name == "README.md":
                continue
            rel = f.relative_to(c.root).as_posix()
            stem = f.stem
            text = f.read_text(encoding="utf-8")
            if not re.fullmatch(pattern, stem):
                out.append(_f(rule, rel, 1, f"{stem} is not a {label} id"))
            elif stem in seen:
                out.append(_f(rule, rel, 1, f"{stem} is not a unique id"))
            seen.add(stem)
            heading = next(((i, l) for i, l in enumerate(text.splitlines(), 1)
                            if l.startswith("# ")), (1, ""))
            if heading[1].strip() != f"# {stem}":
                out.append(_f(rule, rel, heading[0], f"heading is not '# {stem}'"))
            if not _RFC_RE.search(text):
                out.append(_f(rule, rel, 1, f"{stem} uses no RFC 2119 keyword"))
    return out


def _rule_007(c):
    return _unit_ids(c, "R-LINT-007", ("requirements",), _REQ_RE, "R-<comp>-NNN")


def _rule_008(c):
    out = []
    reqs = {}
    for doc in c.of_type("component-requirement"):
        reqs.setdefault(_get(doc, "doc_id"), doc)
    for rid, _owner in c.query("uncovered_requirements"):
        doc = reqs.get(rid)
        if doc is None:
            continue
        out.append(_f("R-LINT-008", _get(doc, "rel_path"), 1,
                      f"{rid} is covered by no acceptance criterion"))
    return out


def _rule_009(c):
    out = []
    for source, target, owner in c.query("dangling_covers"):
        loc = c.covers_loc(source, owner)
        if loc is None:
            continue
        if target.startswith("R-"):
            msg = f"Covers: {target} is not a requirement id in the corpus"
        elif target.startswith("P-"):
            msg = f"Covers: {target} is not a capability id in the corpus"
        else:
            msg = f"Covers: {target} is neither an R-id nor a P-id"
        out.append(_f("R-LINT-009", loc[0], loc[1], msg))
    return out


def _rule_010(c):
    out = []
    for doc in c.of_type("component-acceptance"):
        rel = _get(doc, "rel_path")
        did = _get(doc, "doc_id")
        lines = [l.strip() for l in c.text(doc).splitlines()]
        if not any(re.fullmatch(r"Kind:\s*(compiled|generated-test|llm-judge)", l) for l in lines):
            out.append(_f("R-LINT-010", rel, 1,
                          f"{did} has no Kind: line (compiled, generated-test or llm-judge)"))
        missing = [w for w in ("Given", "When", "Then") if not any(l.startswith(w) for l in lines)]
        if missing:
            out.append(_f("R-LINT-010", rel, 1,
                          f"{did} lacks a complete Given/When/Then block (missing {', '.join(missing)})"))
    return out


def _rule_011_015(c):
    out = []
    gdefs = _get(c.corpus, "glossary_defs")
    for _, _, _, rel, text in c.roots():
        sec = _section(text, "Definitions")
        if sec is None:
            continue
        for line, term, local in _entries(sec[1]):
            glossary = gdefs.get(term.lower())
            if glossary is None:
                continue
            ratio = _overlap(local, glossary)
            if ratio >= 0.8:
                out.append(_f("R-LINT-011", rel, line,
                              f"Definitions entry '{term}' copies the glossary's definition near-verbatim (overlap {ratio:.2f})"))
            elif c.judge is None:
                out.append(_f("R-LINT-015", rel, line,
                              f"Definitions entry '{term}': no model configured; consistency with the glossary not checked",
                              severity="skipped"))
            else:
                verdict = c.judge(term, local, glossary)
                if verdict is None:
                    out.append(_f("R-LINT-015", rel, line,
                                  f"Definitions entry '{term}': the model could not judge consistency with the glossary",
                                  severity="skipped"))
                else:
                    conflicts, rationale = verdict
                    if conflicts:
                        out.append(_f("R-LINT-015", rel, line,
                                      f"Definitions entry '{term}' conflicts with the glossary's definition",
                                      rationale=rationale))
    return out


def _rule_013(c):
    out = []
    for doc in c.of_type("var"):
        fields = []
        for i, line in enumerate(c.text(doc).splitlines(), 1):
            m = re.match(r"-\s+([A-Za-z_]+)\s*:\s*(.*)", re.sub(r"[*`]", "", line).strip())
            if m:
                fields.append((i, m.group(1).lower(), m.group(2).strip()))
        if not any(k == "sensitivity" and v == "secret" for _, k, v in fields):
            continue
        for i, key, _ in fields:
            if key in ("example", "default"):
                out.append(_f("R-LINT-013", _get(doc, "rel_path"), i,
                              f"sensitivity: secret var carries a '{key}' field"))
    return out


def _rule_014(c):
    out = []
    files = [Path(f) for f in _get(c.corpus, "glossary_files")]
    decided = any(re.search(r"bounded[ -]context", _get(d, "body") or "", re.I)
                  for d in c.of_type("architecture"))
    if len(files) > 1 and not decided:
        base = c.root.resolve()
        for f in files:
            rel = f.resolve().relative_to(base).as_posix()
            if rel != "specs/glossary.md":
                out.append(_f("R-LINT-014", rel, 1,
                              f"{rel} is a second glossary file without an architecture-level bounded-context split decision"))
    return out


def _rule_016(c):
    out = []
    for name in sorted(c.components):
        base = c.root / "specs" / "components" / name
        files = []
        for sub in ("requirements", "interface", "acceptance"):
            files += sorted(p for p in (base / sub).rglob("*.md") if p.name != "README.md")
        files += [p for p in [base / "constraints.md"] if p.is_file()]
        for f in files:
            if _has_fm(f.read_text(encoding="utf-8")):
                out.append(_f("R-LINT-016", f.relative_to(c.root).as_posix(), 1,
                              "unit file carries a frontmatter block; frontmatter lives only on component.md"))
    return out


def _rule_017(c):
    return _unit_ids(c, "R-LINT-017", ("interface", "guarantees"), _GUAR_RE, "G-<comp>-NNN")


def _rule_018(c):
    out = []
    for source, target, gid, owner, listed in c.query("guarantee_references"):
        rel, line = c.cid_loc(source, "depends_on_guarantees")
        if gid is None:
            out.append(_f("R-LINT-018", rel, line,
                          f"depends_on_guarantees references '{target}', which is not a guarantee id"))
        elif not listed:
            out.append(_f("R-LINT-018", rel, line,
                          f"depends_on_guarantees references '{target}', owned by {owner}, which depends_on does not list"))
    return out


def _rule_019(c):
    out = []
    rels = {_get(d, "rel_path") for d in c.docs}
    if (c.root / "specs" / "glossary.md").is_file():
        rels.add("specs/glossary.md")
    for rel in sorted(rels):
        text = (c.root / rel).read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            if line != line.rstrip():
                out.append(_f("R-LINT-019", rel, i, "line ends in trailing whitespace"))
    return out


def _rule_024(c):
    out = []
    for _, _, _, rel, text in c.roots():
        sec = _section(text, "Purpose")
        if sec is None:
            continue
        for line, content in sec[1]:
            for m in re.finditer(r"(?<![\w-])D\d+(?!\w)", content):
                out.append(_f("R-LINT-024", rel, line, f"Purpose cites decision {m.group(0)}"))
    return out


def _rule_031(c):
    out = []
    covered = {row[0] for row in c.query("covered_targets")}
    for name in sorted(c.components):
        comp = c.components[name]
        cli = _get(comp, "interface_cli")
        if cli is None:
            continue
        reqs = _get(comp, "requirements") or {}
        ok = any(rid in covered and "interface/cli.md" in (_get(d, "body") or "")
                 for rid, d in reqs.items())
        if not ok:
            out.append(_f("R-LINT-031", _get(cli, "rel_path"), 1,
                          f"{c.name_cid[name]} has no covered requirement citing interface/cli.md "
                          "(see specs/architecture/acceptance-criteria.md)",
                          severity="warn"))
    return out


def _rule_032(c):
    out = []
    if not (c.root / ".hotdocs-tool.json").is_file():
        return out
    tool_gen = _tool_root() / "gen"
    for name, _, _, rel, _ in c.roots():
        if (tool_gen / name).is_dir():
            out.append(_f("R-LINT-032", rel, 1,
                          f"component slug '{name}' is also a tool component under gen/; the project's copy would shadow the tool's"))
    return out


def _asset_messages(c, entry, deps, seen):
    kind, sep, path = entry.partition(":")
    if not sep or not re.fullmatch(_NAME_RE, kind) or not path:
        return [f"asset '{entry}' is not <kind>:<path>"]
    msgs = []
    if path.startswith("/") or "\\" in path:
        msgs.append(f"asset '{entry}': path must be relative with / separators")
    if ".." in path.split("/"):
        msgs.append(f"asset '{entry}': path contains ..")
    if path.endswith(".py"):
        msgs.append(f"asset '{entry}': path ends in .py")
    if kind == "python":
        msgs.append(f"asset '{entry}': python is never declared")
        return msgs
    if kind in seen:
        return msgs
    seen.add(kind)
    definition = c.root / "specs" / "architecture" / f"asset-kind-{kind}.md"
    module = kind.replace("-", "_")
    if not definition.is_file() and not c.adapter(f"kind-{kind}", f"kind_{module}.py"):
        msgs.append(f"asset kind '{kind}' has no definition; run hotdocs kind new {kind}")
    if definition.is_file():
        lines = definition.read_text(encoding="utf-8").splitlines()
        for name in _ASSET_SECTIONS:
            problem = _section_problem(lines, name)
            if problem is not None:
                msgs.append(f"asset kind '{kind}' {problem}")
        if f"comp-kind-{kind}" not in deps:
            msgs.append(f"asset kind '{kind}' is defined in this repository; "
                        f"depends_on must list comp-kind-{kind}")
    return msgs


def _rule_034(c):
    out = []
    for _, _, fm, rel, text in c.roots():
        if "assets" not in fm:
            continue
        line = _key_line(text, "assets")
        value = fm["assets"]
        if not isinstance(value, list):
            out.append(_f("R-LINT-034", rel, line, "assets must be a list of <kind>:<path> strings"))
            continue
        deps = _list(fm.get("depends_on"))
        seen = set()
        for entry in value:
            for msg in _asset_messages(c, entry, deps, seen):
                out.append(_f("R-LINT-034", rel, line, msg))
    return out


def _rule_036(c):
    out = []
    files = [(root, True) for _, root, _, _, _ in c.roots()]
    files += [(doc, False) for doc in c.of_type("product")]
    for doc, is_component in files:
        fm = c.fm(doc)
        if "drivers" not in fm:
            continue
        rel = _get(doc, "rel_path")
        line = _key_line(c.text(doc), "drivers")
        value = fm["drivers"]
        if not isinstance(value, list):
            out.append(_f("R-LINT-036", rel, line, "drivers must be one line: [a, b]"))
            continue
        deps = _list(fm.get("depends_on"))
        for item in value:
            if not re.fullmatch(_NAME_RE, item):
                out.append(_f("R-LINT-036", rel, line, f"driver '{item}' is not a driver name"))
                continue
            module = item.replace("-", "_")
            defined = (c.root / "specs" / "architecture" / f"test-driver-{item}.md").is_file()
            if not defined and not c.adapter(f"driver-{item}", f"driver_{module}.py"):
                out.append(_f("R-LINT-036", rel, line,
                              f"test driver '{item}' has no definition or adapter"))
            if is_component and defined and f"comp-driver-{item}" not in deps:
                out.append(_f("R-LINT-036", rel, line,
                              f"test driver '{item}' is defined in this repository; "
                              f"depends_on must list comp-driver-{item}"))
    return out


def _rule_037(c):
    return [
        _f("R-LINT-037", d.relative_to(c.root).as_posix() + "/", 1,
           f"specs/components/{d.name}/ has no component.md")
        for d in c.orphans
    ]


def _tested_by_ok(c, after, rel):
    m = re.fullmatch(r"Tested by: comp-(\S+)", after)
    if m is None:
        return False
    lib = _get(c.components.get(m.group(1)), "interface_library")
    body = _get(lib, "body") or ""
    return any(l.strip().startswith("Implements:") and rel in re.findall(r"[^\s`,]+", l)
               for l in body.splitlines())


def _rule_039(c):
    blocks = []
    for doc in c.of_type("architecture"):
        rel = _get(doc, "rel_path")
        lines = c.text(doc).splitlines()
        i = 0
        while i < len(lines):
            m = _FENCE_RE.fullmatch(lines[i].strip())
            if m is None:
                i += 1
                continue
            fence = m.group(1)
            close = next((j for j in range(i + 1, len(lines)) if lines[j].strip() == fence),
                         len(lines))
            after = (lines[close + 1:close + 2] or [""])[0].strip()
            blocks.append((rel, i + 1, m.group(2).strip(), after))
            i = close + 1
    counts = Counter(b[2] for b in blocks)
    out = []
    for rel, line, name, after in blocks:
        if not re.fullmatch(_SHARED_NAME_RE, name):
            out.append(_f("R-LINT-039", rel, line, f"shared block {name}: invalid name"))
        if counts[name] > 1:
            out.append(_f("R-LINT-039", rel, line, f"shared block {name}: name used twice"))
        if not _tested_by_ok(c, after, rel):
            out.append(_f("R-LINT-039", rel, line,
                          f"shared block {name}: needs a Tested by line naming a component that implements {rel}"))
    return out


def _rule_040(c):
    out = []
    for _, _, fm, rel, text in c.roots():
        if "context_interfaces" not in fm:
            continue
        line = _key_line(text, "context_interfaces")
        value = fm["context_interfaces"]
        if not isinstance(value, list):
            out.append(_f("R-LINT-040", rel, line, "context_interfaces must be one line: [a, b]"))
            continue
        direct = _list(fm.get("depends_on"))
        far = set()
        for d in direct:
            far |= c.reach(d)
        for item in value:
            if item in direct:
                out.append(_f("R-LINT-040", rel, line,
                              f"context interface '{item}' is already a direct dependency"))
            elif item not in far:
                out.append(_f("R-LINT-040", rel, line,
                              f"context interface '{item}' is not a transitive dependency"))
    return out


_RULES = (
    _rule_001,
    _rule_002,
    _rule_003,
    _rule_004,
    _rule_005_006,
    _rule_007,
    _rule_008,
    _rule_009,
    _rule_010,
    _rule_011_015,
    _rule_013,
    _rule_014,
    _rule_016,
    _rule_017,
    _rule_018,
    _rule_019,
    _rule_024,
    _rule_031,
    _rule_032,
    _rule_034,
    _rule_036,
    _rule_037,
    _rule_039,
    _rule_040,
)


# ---------------------------------------------------------------- lint


def _keep(file, targets, root):
    if targets is None:
        return True
    fp = (root / file).resolve()
    return any(fp == t or t in fp.parents for t in targets)


def lint(paths, repo_root, strict=False, judge=None) -> LintReport:
    repo_root = Path(repo_root)
    loader = _load(repo_root, "corpus-loader", "corpus_loader")
    corpus = loader.load_corpus(repo_root)
    gqe = _load(repo_root, "graph-query-engine", "graph_query_engine")
    sql_text = (Path(__file__).parent / "sql" / "rules.sql").read_text(encoding="utf-8")
    queries = {_get(s, "name"): _get(s, "sql") for s in gqe.split_sql(sql_text)}
    ctx = _Ctx(repo_root, corpus, queries, judge)
    findings = [f for rule in _RULES for f in rule(ctx)]
    for slug, name in (("citation-checker", "citation_checker"), ("size-checker", "size_checker")):
        checker = _load(repo_root, slug, name)
        for d in checker.check(repo_root):
            findings.append(Finding(_get(d, "rule_id"), _get(d, "severity"), _get(d, "file"),
                                    _get(d, "line"), _get(d, "message")))
    upstream = _load(repo_root, "upstream-linker", "upstream_linker")
    for d in upstream.check(repo_root):
        findings.append(Finding("R-LINT-041", "fail", _get(d, "file"), 1, _get(d, "message")))
    targets = None if paths is None else [(repo_root / p).resolve() for p in paths]
    return LintReport([f for f in findings if _keep(f.file, targets, repo_root)], strict)


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    fmt = "text"
    strict = False
    repo = None
    paths = []
    i = 0
    while i < len(args):
        arg = args[i]
        name, eq, value = arg.partition("=")
        if name in ("--format", "--repo-root"):
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = args[i]
            if name == "--format":
                fmt = value
            else:
                repo = value
        elif arg == "--strict":
            strict = True
        elif arg.startswith("-"):
            return _usage_error(f"unknown argument {arg}")
        else:
            paths.append(arg)
        i += 1
    if fmt not in ("text", "json"):
        return _usage_error(f"--format must be json or text, not '{fmt}'")
    if repo is None:
        proc = subprocess.run(["git", "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            return _usage_error("not in a git repository; pass --repo-root")
        repo = proc.stdout.strip()
    root = Path(repo)
    if not root.is_dir():
        return _usage_error(f"cannot read {repo}")
    for p in paths:
        if not (root / p).exists():
            return _usage_error(f"cannot read {p}")
    report = lint([Path(p) for p in paths] or None, root, strict=strict)
    if fmt == "json":
        print(json.dumps(report.to_json(), indent=2))
    else:
        for f in report.findings:
            print(f"{f.file}:{f.line}: {f.severity} {f.rule_id}: {f.message}")
            if f.rationale is not None:
                print(f"    rationale: {f.rationale}")
        print(f"{report.hard_failures} hard failure(s), {report.warnings} warning(s), "
              f"{report.skipped} skipped")
    return 1 if report.hard_failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
