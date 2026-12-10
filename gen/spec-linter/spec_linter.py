"""Spec linter: validates a spec corpus against the structural, traceability,
citation and size-cap rules before anything downstream runs."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

_LOADED: dict = {}


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_dep(repo_root, slug):
    name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    path = base / f"{name}.py"
    locations = None
    if not path.is_file():
        path = base / name / "__init__.py"
        locations = [str(path.parent)]
    key = str(path.resolve())
    if key not in _LOADED:
        spec = importlib.util.spec_from_file_location(
            name, path, submodule_search_locations=locations)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        _LOADED[key] = module
    return _LOADED[key]


load_corpus = _load_dep(_tool_root(), "corpus-loader").load_corpus


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


# ---------------------------------------------------------------- report


@dataclass
class Finding:
    rule_id: str
    severity: str
    file: str
    line: int
    message: str
    rationale: Any = None

    def _as_dict(self) -> dict:
        out = {"rule_id": self.rule_id, "severity": self.severity,
               "file": self.file, "line": self.line, "message": self.message}
        if self.rationale is not None:
            out["rationale"] = self.rationale
        return out

    def to_json(self) -> str:
        return json.dumps(self._as_dict())


@dataclass
class LintReport:
    findings: list = field(default_factory=list)
    strict: bool = False

    def _count(self, severity) -> int:
        return sum(1 for f in self.findings if f.severity == severity)

    @property
    def hard_failures(self) -> int:
        return self._count("fail") + (self._count("warn") if self.strict else 0)

    @property
    def warnings(self) -> int:
        return self._count("warn")

    @property
    def skipped(self) -> int:
        return self._count("skipped")

    def to_json(self) -> str:
        return json.dumps({
            "findings": [f._as_dict() for f in self.findings],
            "summary": {"hard_failures": self.hard_failures,
                        "warnings": self.warnings, "skipped": self.skipped},
        }, indent=2)

    def to_text(self) -> str:
        lines = [f"{f.file}:{f.line}: {f.severity} {f.rule_id}: {f.message}"
                 for f in self.findings]
        lines.append(f"{self.hard_failures} hard failure(s), {self.warnings} "
                     f"warning(s), {self.skipped} skipped")
        return "\n".join(lines)


def _f(rule_id, file, line, message, severity="fail", rationale=None):
    return Finding(rule_id, severity, file, line, message, rationale)


# ---------------------------------------------------------------- helpers

_FM_TYPES = ("component-root", "product", "architecture", "var", "decision")
_REQUIRED = ("id", "title", "status", "owners")
_STATUSES = ("draft", "ratified", "deprecated")
_LIST_FIELDS = ("depends_on", "realizes", "uses_var", "depends_on_guarantees", "builds_on")
_RFC2119 = re.compile(r"\b(MUST|SHALL|SHOULD|MAY|REQUIRED|RECOMMENDED|OPTIONAL)\b")
_ENTRY = re.compile(r"- \*\*(.+?)\*\*(.*)")
_FIELD = re.compile(r"^\s*[-*]\s+[`*]*([A-Za-z_]+)[`*]*\s*:\s*(.*)$")
_NAME = re.compile(r"[a-z][a-z0-9-]*")
_CS_HEAD = re.compile(r"###\s+(CS-[A-Za-z0-9_-]+)")
_SECTIONS = ("Layout", "Environment", "Surface", "Running criteria",
             "Strength check", "Test author guidance", "Generator guidance")


def _lines(path) -> list:
    return Path(path).read_text(encoding="utf-8").splitlines()


def _key_line(path, key) -> int:
    for n, line in enumerate(_lines(path), 1):
        if line.startswith(key + ":"):
            return n
    return 1


def _section(lines, name):
    """The (line number, text) pairs of section `## name`, or None."""
    for i, line in enumerate(lines):
        if line.strip() == f"## {name}":
            out = []
            for j in range(i + 1, len(lines)):
                if lines[j].startswith("## "):
                    break
                out.append((j + 1, lines[j]))
            return out
    return None


def _lst(value) -> list:
    return value if isinstance(value, list) else []


def _within(file, targets) -> bool:
    fp = PurePosixPath(file)
    return any(fp == t or t in fp.parents for t in targets)


def _has_adapter(ctx, prefix, name) -> bool:
    rel = Path("gen") / f"{prefix}-{name}" / f"{prefix}_{name.replace('-', '_')}.py"
    return (ctx.root / rel).is_file() or (_tool_root() / rel).is_file()


class _Ctx:
    def __init__(self, repo_root, corpus, sql, judge):
        self.root = Path(repo_root).resolve()
        self.corpus = corpus
        self.docs = list(_get(corpus, "docs"))
        self.id_index = _get(corpus, "id_index")
        self.graph = _get(corpus, "graph")
        self.sql = sql
        self.judge = judge
        comps = _get(corpus, "components")
        self.components = [(n, c) for n, c in sorted(comps.items())
                           if _get(c, "root") is not None]

    def query(self, name):
        return self.graph.execute(self.sql[name]).fetchall()

    def docs_of(self, *types):
        return [d for d in self.docs if _get(d, "doc_type") in types]

    def rel(self, path) -> str:
        return Path(path).resolve().relative_to(self.root).as_posix()

    def comp_doc(self, comp_id):
        return self.id_index[comp_id]


def _ref_message(edge_type, target, exists, deprecated):
    if not exists:
        return f"{edge_type} references '{target}', which does not exist"
    if deprecated:
        return f"{edge_type} references '{target}', which is deprecated"
    return None


def _cycle_groups(pairs) -> list:
    reach: dict = {}
    for s, t in pairs:
        reach.setdefault(s, {s}).add(t)
    groups = []
    for s in sorted(reach):
        group = sorted(reach[s])
        if group not in groups:
            groups.append(group)
    return groups


def _reach(adj, start) -> set:
    seen: set = set()
    stack = list(adj.get(start, []))
    while stack:
        node = stack.pop()
        if node not in seen:
            seen.add(node)
            stack.extend(adj.get(node, []))
    return seen


def _overlap(local, gloss) -> float:
    g = set(re.findall(r"\w+", gloss.lower()))
    loc = set(re.findall(r"\w+", local.lower()))
    return len(g & loc) / len(g) if g else 0.0


def _definition_entries(ctx) -> list:
    gdefs = _get(ctx.corpus, "glossary_defs")
    out = []
    for _name, comp in ctx.components:
        root = _get(comp, "root")
        entries: list = []
        for n, line in _section(_lines(_get(root, "path")), "Definitions") or []:
            m = _ENTRY.match(line)
            if m:
                entries.append([n, m.group(1), [m.group(2)]])
            elif entries:
                entries[-1][2].append(line)
        for n, term, parts in entries:
            gloss = gdefs.get(term.lower())
            if gloss is not None:
                local = "\n".join(parts).lstrip("—- \t\r\n").strip()
                out.append((_get(root, "rel_path"), n, term, local, gloss))
    return out


# ---------------------------------------------------------------- rules


def _r001(ctx):
    out = []
    for doc in ctx.docs_of(*_FM_TYPES):
        fm = _get(doc, "frontmatter")
        rel, path = _get(doc, "rel_path"), _get(doc, "path")
        for key in _REQUIRED:
            if fm.get(key) in (None, "", []):
                out.append(_f("R-LINT-001", rel, _key_line(path, key),
                              f"missing required frontmatter field '{key}'"))
        if fm.get("status") and fm["status"] not in _STATUSES:
            out.append(_f("R-LINT-001", rel, _key_line(path, "status"),
                          f"status '{fm['status']}' is not draft, ratified or deprecated"))
        for key in _LIST_FIELDS:
            if key in fm and not isinstance(fm[key], list):
                out.append(_f("R-LINT-001", rel, _key_line(path, key),
                              f"frontmatter field '{key}' must be a list"))
        if "sealed" in fm and not isinstance(fm["sealed"], bool):
            out.append(_f("R-LINT-001", rel, _key_line(path, "sealed"),
                          "frontmatter field 'sealed' must be a boolean"))
    return out


def _r002(ctx):
    out = []
    for doc in ctx.docs_of(*_FM_TYPES):
        fm = _get(doc, "frontmatter")
        if fm.get("status") != "ratified":
            continue
        rel, path = _get(doc, "rel_path"), _get(doc, "path")
        line = _key_line(path, "status")
        if any(t.strip() for _, t in _section(_lines(path), "Open questions") or []):
            out.append(_f("R-LINT-002", rel, line,
                          "status: ratified with a non-empty Open questions section"))
        if not fm.get("last_ratified_commit"):
            out.append(_f("R-LINT-002", rel, line,
                          "status: ratified without a last_ratified_commit"))
    return out


def _r003(ctx):
    out = []
    deprecated = {row[0]: row[1] for row in ctx.query("deprecated_status")}
    for src, edge_type, target in ctx.query("reference_edges"):
        msg = _ref_message(edge_type, target, target in deprecated, deprecated.get(target))
        if msg:
            doc = ctx.comp_doc(src)
            out.append(_f("R-LINT-003", _get(doc, "rel_path"),
                          _key_line(_get(doc, "path"), edge_type), msg))
    for doc in ctx.docs_of("architecture"):
        for target in _lst(_get(doc, "frontmatter").get("depends_on")):
            tdoc = ctx.id_index.get(target)
            msg = _ref_message(
                "depends_on", target, tdoc is not None,
                tdoc is not None and _get(tdoc, "frontmatter").get("status") == "deprecated")
            if msg:
                out.append(_f("R-LINT-003", _get(doc, "rel_path"),
                              _key_line(_get(doc, "path"), "depends_on"), msg))
    return out


def _r004(ctx):
    out = []
    pairs = [(row[0], row[1]) for row in ctx.query("dependency_cycles")]
    adj = {_get(d, "doc_id"): _lst(_get(d, "frontmatter").get("depends_on"))
           for d in ctx.docs_of("architecture")}
    reach = {a: _reach(adj, a) for a in adj}
    pairs += [(a, b) for a in sorted(adj) for b in sorted(reach[a])
              if a in reach.get(b, set())]
    for group in _cycle_groups(pairs):
        doc = ctx.comp_doc(group[0])
        out.append(_f("R-LINT-004", _get(doc, "rel_path"),
                      _key_line(_get(doc, "path"), "depends_on"),
                      f"depends_on cycle: {', '.join(group)}"))
    return out


def _r005(ctx):
    out = []
    for _name, comp in ctx.components:
        root = _get(comp, "root")
        fm, rel, path = _get(root, "frontmatter"), _get(root, "rel_path"), _get(root, "path")
        sealed = fm.get("sealed") is True
        if sealed and not fm.get("source_path"):
            out.append(_f("R-LINT-005", rel, _key_line(path, "sealed"),
                          "sealed: true without a source_path"))
        if fm.get("source_path") and not sealed:
            out.append(_f("R-LINT-005", rel, _key_line(path, "source_path"),
                          "source_path set but sealed is not true"))
    return out


def _r006(ctx):
    out = []
    for _name, comp in ctx.components:
        root = _get(comp, "root")
        fm = _get(root, "frontmatter")
        if fm.get("sealed") is not True and not _lst(fm.get("realizes")):
            out.append(_f("R-LINT-006", _get(root, "rel_path"),
                          _key_line(_get(root, "path"), "realizes"),
                          "non-sealed component has no realizes entries"))
    return out


def _unit_ids(ctx, rule_id, sub, prefix):
    pattern = re.compile(prefix + r"-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}")
    out = []
    seen: set = set()
    for name, _comp in ctx.components:
        folder = ctx.root / "specs" / "components" / name / sub
        for path in sorted(p for p in folder.glob("*.md") if p.name != "README.md"):
            rel = path.relative_to(ctx.root).as_posix()
            stem = path.stem
            lines = _lines(path)
            if not pattern.fullmatch(stem):
                out.append(_f(rule_id, rel, 1, f"{stem} is not a {prefix}-<comp>-NNN id"))
            heading = next((ln.strip() for ln in lines if ln.startswith("# ")), None)
            if heading != f"# {stem}":
                out.append(_f(rule_id, rel, 1, f"{stem}: heading is not '# {stem}'"))
            if stem in seen:
                out.append(_f(rule_id, rel, 1, f"{stem} duplicates an id already used"))
            seen.add(stem)
            if not _RFC2119.search("\n".join(lines)):
                out.append(_f(rule_id, rel, 1, f"{stem} uses no RFC 2119 keyword"))
    return out


def _r007(ctx):
    return _unit_ids(ctx, "R-LINT-007", "requirements", "R")


def _r008(ctx):
    out = []
    for rid, owner in ctx.query("uncovered_requirements"):
        rel = f"specs/components/{owner.removeprefix('comp-')}/requirements/{rid}.md"
        out.append(_f("R-LINT-008", rel, 1, f"{rid} has no covering acceptance criterion"))
    return out


def _r009(ctx):
    out = []
    scenarios = {}
    for doc in ctx.docs_of("product"):
        lines = _lines(_get(doc, "path"))
        for i, line in enumerate(lines):
            m = _CS_HEAD.match(line)
            if m:
                n = next((j + 1 for j in range(i + 1, len(lines))
                          if lines[j].strip().startswith("Covers:")), i + 1)
                scenarios[m.group(1)] = (_get(doc, "rel_path"), n)
    for src, target, owner in ctx.query("dangling_covers"):
        if owner:
            rel = f"specs/components/{owner.removeprefix('comp-')}/acceptance/{src}.md"
            line = next((n for n, ln in enumerate(_lines(ctx.root / rel), 1)
                         if "Covers:" in ln), 1)
        else:
            rel, line = scenarios[src]
        if target.startswith("R-"):
            msg = f"{src} covers '{target}', which is not a real requirement (R-id)"
        elif target.startswith("P-"):
            msg = f"{src} covers '{target}', which is not a real capability (P-id)"
        else:
            msg = f"{src} covers '{target}', which is neither an R-id nor a P-id"
        out.append(_f("R-LINT-009", rel, line, msg))
    return out


def _r010(ctx):
    out = []
    for doc in ctx.docs_of("component-acceptance"):
        cid, rel = _get(doc, "doc_id"), _get(doc, "rel_path")
        stripped = [ln.strip() for ln in _lines(_get(doc, "path"))]
        if not any(re.fullmatch(r"Kind:\s*(compiled|generated-test|llm-judge)", s)
                   for s in stripped):
            out.append(_f("R-LINT-010", rel, 1,
                          f"{cid} has no Kind: line (compiled, generated-test or llm-judge)"))
        missing = [w for w in ("Given", "When", "Then")
                   if not any(s.startswith(w) for s in stripped)]
        if missing:
            out.append(_f("R-LINT-010", rel, 1,
                          f"{cid} lacks a complete Given/When/Then block "
                          f"(missing {', '.join(missing)})"))
    return out


def _r011(ctx):
    out = []
    for rel, n, term, local, gloss in _definition_entries(ctx):
        ratio = _overlap(local, gloss)
        if ratio >= 0.8:
            out.append(_f("R-LINT-011", rel, n,
                          f"Definitions entry '{term}' near-verbatim restates the "
                          f"glossary's definition (overlap {ratio:.2f})"))
    return out


def _r013(ctx):
    out = []
    for doc in ctx.docs_of("var"):
        fields = {}
        for n, line in enumerate(_lines(_get(doc, "path")), 1):
            m = _FIELD.match(line)
            if m:
                fields.setdefault(m.group(1).lower(), (n, m.group(2).strip("`* \t")))
        if fields.get("sensitivity", (0, ""))[1] == "secret":
            for name in ("example", "default"):
                if name in fields:
                    out.append(_f("R-LINT-013", _get(doc, "rel_path"), fields[name][0],
                                  f"secret var declaration carries '{name}'"))
    return out


def _r014(ctx):
    files = [ctx.rel(g) for g in _get(ctx.corpus, "glossary_files")]
    if len(files) <= 1:
        return []
    if any(re.search(r"bounded[ -]context", _get(d, "body").lower())
           for d in ctx.docs_of("architecture")):
        return []
    return [_f("R-LINT-014", rel, 1,
               f"{rel} is a second glossary-like file with no architecture-level "
               f"bounded-context split decision")
            for rel in files if rel != "specs/glossary.md"]


def _r015(ctx):
    out = []
    for rel, n, term, local, gloss in _definition_entries(ctx):
        if _overlap(local, gloss) >= 0.8:
            continue
        if ctx.judge is None:
            out.append(_f("R-LINT-015", rel, n,
                          f"R-LINT-015 skipped for '{term}': no model configured",
                          severity="skipped"))
            continue
        verdict = ctx.judge(term, local, gloss)
        if verdict is None:
            out.append(_f("R-LINT-015", rel, n,
                          f"R-LINT-015 skipped for '{term}': the model could not judge",
                          severity="skipped"))
        elif verdict[0]:
            out.append(_f("R-LINT-015", rel, n,
                          f"Definitions entry '{term}' conflicts with the glossary's definition",
                          rationale=verdict[1]))
    return out


def _r016(ctx):
    out = []
    for name, _comp in ctx.components:
        cdir = ctx.root / "specs" / "components" / name
        files = [p for sub in ("requirements", "interface", "acceptance")
                 for p in (cdir / sub).rglob("*.md")]
        files.append(cdir / "constraints.md")
        for path in sorted(p for p in files if p.is_file() and p.name != "README.md"):
            lines = _lines(path)
            if lines and lines[0].rstrip() == "---" and any(
                    ln.rstrip() == "---" for ln in lines[1:]):
                out.append(_f("R-LINT-016", path.relative_to(ctx.root).as_posix(), 1,
                              "unit file carries a frontmatter block; frontmatter "
                              "lives only on component.md"))
    return out


def _r017(ctx):
    return _unit_ids(ctx, "R-LINT-017", "interface/guarantees", "G")


def _r018(ctx):
    out = []
    for src, target, gid, owner, listed in ctx.query("guarantee_references"):
        doc = ctx.comp_doc(src)
        rel = _get(doc, "rel_path")
        line = _key_line(_get(doc, "path"), "depends_on_guarantees")
        if gid is None:
            out.append(_f("R-LINT-018", rel, line,
                          f"depends_on_guarantees references '{target}', which is not "
                          f"an existing guarantee"))
        elif not listed:
            out.append(_f("R-LINT-018", rel, line,
                          f"depends_on_guarantees references '{target}', owned by "
                          f"{owner}, which depends_on does not list"))
    return out


def _r019(ctx):
    out = []
    files = sorted({_get(d, "rel_path") for d in ctx.docs}
                   | {ctx.rel(g) for g in _get(ctx.corpus, "glossary_files")})
    for rel in files:
        for n, line in enumerate(_lines(ctx.root / rel), 1):
            if line != line.rstrip():
                out.append(_f("R-LINT-019", rel, n, "line ends in trailing whitespace"))
    return out


def _r024(ctx):
    out = []
    for _name, comp in ctx.components:
        root = _get(comp, "root")
        for n, line in _section(_lines(_get(root, "path")), "Purpose") or []:
            for d in re.findall(r"\bD\d+\b", line):
                out.append(_f("R-LINT-024", _get(root, "rel_path"), n,
                              f"Purpose cites decision {d}"))
    return out


def _r031(ctx):
    out = []
    covered = {row[0] for row in ctx.query("covered_targets")}
    for name, comp in ctx.components:
        cli = _get(comp, "interface_cli")
        if cli is None:
            continue
        if not any("interface/cli.md" in _get(req, "body") and rid in covered
                   for rid, req in _get(comp, "requirements").items()):
            out.append(_f("R-LINT-031", _get(cli, "rel_path"), 1,
                          f"comp-{name} has no requirement citing interface/cli.md that a "
                          f"criterion covers (specs/architecture/acceptance-criteria.md)",
                          severity="warn"))
    return out


def _r032(ctx):
    if not (ctx.root / ".hotdocs-tool.json").exists():
        return []
    gen = _tool_root() / "gen"
    return [_f("R-LINT-032", _get(_get(comp, "root"), "rel_path"), 1,
               f"component '{name}' would shadow the tool's own gen/{name}/")
            for name, comp in ctx.components if (gen / name).is_dir()]


def _r034(ctx):
    out = []
    for _name, comp in ctx.components:
        root = _get(comp, "root")
        fm = _get(root, "frontmatter")
        if "assets" not in fm:
            continue
        rel = _get(root, "rel_path")
        line = _key_line(_get(root, "path"), "assets")

        def fail(msg):
            out.append(_f("R-LINT-034", rel, line, msg))

        assets = fm["assets"]
        if not isinstance(assets, list):
            fail("assets must be a list of <kind>:<path> strings")
            continue
        deps = _lst(fm.get("depends_on"))
        seen: set = set()
        for entry in assets:
            kind, colon, apath = entry.partition(":")
            if not colon or not _NAME.fullmatch(kind) or not apath:
                fail(f"asset '{entry}' is not <kind>:<path>")
                continue
            if apath.startswith("/") or "\\" in apath:
                fail(f"asset '{entry}': path must be relative with / separators")
            if ".." in apath.split("/"):
                fail(f"asset '{entry}': path contains ..")
            if apath.endswith(".py"):
                fail(f"asset '{entry}': path ends in .py")
            if kind == "python":
                fail(f"asset '{entry}': python is never declared")
                continue
            if kind in seen:
                continue
            seen.add(kind)
            defn = ctx.root / "specs" / "architecture" / f"asset-kind-{kind}.md"
            if not defn.is_file() and not _has_adapter(ctx, "kind", kind):
                fail(f"asset kind '{kind}' has no definition; run hotdocs kind new {kind}")
            if defn.is_file():
                dlines = _lines(defn)
                for sec in _SECTIONS:
                    body = _section(dlines, sec)
                    if body is None:
                        fail(f"asset kind '{kind}' definition lacks section '{sec}'")
                    elif not any(t.strip() for _, t in body):
                        fail(f"asset kind '{kind}' definition has empty section '{sec}'")
                if f"comp-kind-{kind}" not in deps:
                    fail(f"asset kind '{kind}' is defined in this repository; "
                         f"depends_on must list comp-kind-{kind}")
    return out


def _r036(ctx):
    out = []
    for doc in ctx.docs_of("component-root", "product"):
        fm = _get(doc, "frontmatter")
        if "drivers" not in fm:
            continue
        rel = _get(doc, "rel_path")
        line = _key_line(_get(doc, "path"), "drivers")
        items = fm["drivers"]
        if not isinstance(items, list):
            out.append(_f("R-LINT-036", rel, line, "drivers must be one line: [a, b]"))
            continue
        deps = _lst(fm.get("depends_on"))
        for item in items:
            if not _NAME.fullmatch(item):
                out.append(_f("R-LINT-036", rel, line, f"driver '{item}' is not a driver name"))
                continue
            defined = (ctx.root / "specs" / "architecture" / f"test-driver-{item}.md").is_file()
            if not defined and not _has_adapter(ctx, "driver", item):
                out.append(_f("R-LINT-036", rel, line,
                              f"test driver '{item}' has no definition or adapter"))
            if (_get(doc, "doc_type") == "component-root" and defined
                    and f"comp-driver-{item}" not in deps):
                out.append(_f("R-LINT-036", rel, line,
                              f"test driver '{item}' is defined in this repository; "
                              f"depends_on must list comp-driver-{item}"))
    return out


def _orphan_dirs(root) -> list:
    base = root / "specs" / "components"
    dirs = sorted(base.iterdir()) if base.is_dir() else []
    return [d for d in dirs if d.is_dir() and not (d / "component.md").is_file()
            and any(p.is_file() for p in d.rglob("*"))]


_RULES = (_r001, _r002, _r003, _r004, _r005, _r006, _r007, _r008, _r009, _r010,
          _r011, _r013, _r014, _r015, _r016, _r017, _r018, _r019, _r024, _r031,
          _r032, _r034, _r036)


def lint(paths, repo_root, strict=False, judge=None) -> LintReport:
    repo_root = Path(repo_root)
    corpus = _load_dep(repo_root, "corpus-loader").load_corpus(repo_root)
    gqe = _load_dep(repo_root, "graph-query-engine")
    text = (Path(__file__).parent / "sql" / "rules.sql").read_text(encoding="utf-8")
    sql = {_get(s, "name"): _get(s, "sql") for s in gqe.split_sql(text)}
    ctx = _Ctx(repo_root, corpus, sql, judge)

    orphans = _orphan_dirs(ctx.root)
    orphan_paths = [PurePosixPath("specs/components", d.name) for d in orphans]
    findings = [f for rule in _RULES for f in rule(ctx)
                if not _within(f.file, orphan_paths)]
    findings += [_f("R-LINT-037", f"specs/components/{d.name}/", 1,
                    f"specs/components/{d.name}/ has no component.md") for d in orphans]

    for slug in ("citation-checker", "size-checker"):
        for item in _load_dep(repo_root, slug).check(repo_root):
            findings.append(Finding(_get(item, "rule_id"), _get(item, "severity"),
                                    _get(item, "file"), _get(item, "line"),
                                    _get(item, "message")))

    if paths is not None:
        targets = [PurePosixPath(
            (Path(p) if Path(p).is_absolute() else ctx.root / p)
            .resolve().relative_to(ctx.root).as_posix()) for p in paths]
        findings = [f for f in findings if _within(f.file, targets)]
    return LintReport(findings, strict)


# ---------------------------------------------------------------- CLI

USAGE = "usage: hotdocs lint [<path>...] [--format=json|text] [--strict] [--repo-root=<dir>]"


class _UsageError(Exception):
    pass


def _parse(argv):
    values = {"--format": "text", "--repo-root": None}
    strict = False
    raw_paths = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        name, eq, val = tok.partition("=")
        if name in values:
            if not eq:
                i += 1
                if i == len(argv):
                    raise _UsageError(f"{name} needs a value")
                val = argv[i]
            values[name] = val
        elif tok == "--strict":
            strict = True
        elif tok.startswith("-"):
            raise _UsageError(f"unknown argument {tok}")
        else:
            raw_paths.append(tok)
        i += 1
    if values["--format"] not in ("text", "json"):
        raise _UsageError(f"--format must be json or text, not {values['--format']}")
    if values["--repo-root"] is None:
        cwd = Path.cwd()
        repo_root = next((p for p in (cwd, *cwd.parents) if (p / ".git").exists()), None)
        if repo_root is None:
            raise _UsageError("not in a git repository; pass --repo-root")
    else:
        repo_root = Path(values["--repo-root"])
        if not repo_root.is_dir():
            raise _UsageError(f"repo root {repo_root} is not a directory")
    paths = []
    for raw in raw_paths:
        p = Path(raw) if Path(raw).is_absolute() else repo_root / raw
        if not p.exists():
            raise _UsageError(f"unreadable path {raw}")
        paths.append(p)
    return (paths or None), repo_root, values["--format"], strict


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    try:
        paths, repo_root, fmt, strict = _parse(argv)
    except _UsageError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    report = lint(paths, repo_root, strict=strict)
    print(report.to_json() if fmt == "json" else report.to_text())
    return 1 if report.hard_failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
