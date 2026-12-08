"""Spec linter: mechanically validates a spec corpus before anything downstream runs."""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

USAGE = "usage: hotdocs lint [<path>...] [--format=json|text] [--strict] [--repo-root=<dir>]"

_RFC2119 = re.compile(r"\b(MUST|SHOULD|MAY|SHALL|REQUIRED|RECOMMENDED|OPTIONAL)\b")
_NAME = re.compile(r"[a-z][a-z0-9-]*")
_FM_TYPES = ("component-root", "product", "architecture", "var", "decision")
_LIST_FIELDS = ("depends_on", "realizes", "uses_var", "depends_on_guarantees", "builds_on")
_KIND_SECTIONS = (
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
)


# --------------------------------------------------------------------------- report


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
        return sum(1 for f in self.findings if f.severity in counted)

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warn")

    @property
    def skipped(self) -> int:
        return sum(1 for f in self.findings if f.severity == "skipped")

    def to_json(self) -> dict:
        return {
            "findings": [f.to_json() for f in self.findings],
            "summary": {
                "hard_failures": self.hard_failures,
                "warnings": self.warnings,
                "skipped": self.skipped,
            },
        }


# --------------------------------------------------------------------------- dependencies

_MODULES: dict = {}


def _get(obj, name, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_dep(repo_root, slug):
    name = slug.replace("-", "_")
    base = Path(repo_root) / "gen" / slug
    if not base.is_dir():
        base = _tool_root() / "gen" / slug
    init = base / name / "__init__.py"
    if init.is_file():
        spec = importlib.util.spec_from_file_location(
            name, init, submodule_search_locations=[str(init.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location(name, base / f"{name}.py")
    key = spec.origin
    if key not in _MODULES:
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        _MODULES[key] = module
    return _MODULES[key]


def __getattr__(name):
    if name == "load_corpus":
        return getattr(_load_dep(_tool_root(), "corpus-loader"), "load_corpus")
    raise AttributeError(name)


# --------------------------------------------------------------------------- text helpers


def _fm_close(lines) -> int:
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return i
    return 0


def _key_value(lines, key):
    for i in range(1, _fm_close(lines)):
        if lines[i].startswith(key + ":"):
            return lines[i][len(key) + 1:]
    return None


def _key_line(lines, key) -> int:
    for i in range(1, _fm_close(lines)):
        if lines[i].startswith(key + ":"):
            return i + 1
    return 1


def _section(lines, name):
    for i, line in enumerate(lines):
        if line.rstrip() == "## " + name:
            out = []
            for j in range(i + 1, len(lines)):
                if lines[j].startswith("## "):
                    break
                out.append((j + 1, lines[j]))
            return out
    return None


def _one_line_list(value):
    v = value.strip()
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1]
        return [s.strip() for s in inner.split(",")] if inner.strip() else []
    return None


def _as_list(value):
    return value if isinstance(value, list) else []


def _slug(comp_id) -> str:
    return str(comp_id).removeprefix("comp-")


def _comp_file(comp_id) -> str:
    return f"specs/components/{_slug(comp_id)}/component.md"


def _rel(repo_root: Path, path) -> str:
    return Path(path).resolve().relative_to(repo_root.resolve()).as_posix()


def _first_line(lines, pred, start) -> int:
    return next((i + 1 for i in range(start, len(lines)) if pred(lines[i])), start + 1)


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _overlap(local, gloss) -> float:
    g = _tokens(gloss)
    return len(_tokens(local) & g) / max(len(g), 1)


def _adapter_exists(repo_root: Path, rel: Path) -> bool:
    return (repo_root / rel).is_file() or (_tool_root() / rel).is_file()


def _cycle_groups(pairs):
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x

    for s, t in pairs:
        parent[find(s)] = find(t)
    groups: dict = {}
    for x in list(parent):
        groups.setdefault(find(x), set()).add(x)
    return sorted(sorted(g) for g in groups.values())


def _reach(adj, start):
    seen, stack = set(), list(adj.get(start, []))
    while stack:
        node = stack.pop()
        if node not in seen:
            seen.add(node)
            stack.extend(adj.get(node, []))
    return seen


# --------------------------------------------------------------------------- context


class _Ctx:
    def __init__(self, repo_root, corpus, queries, judge):
        self.repo_root = repo_root
        self.corpus = corpus
        self.queries = queries
        self.judge = judge
        self.graph = _get(corpus, "graph")
        self.findings: list = []
        self._lines: dict = {}

    def lines(self, rel):
        if rel not in self._lines:
            path = self.repo_root / rel
            self._lines[rel] = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
        return self._lines[rel]

    def add(self, rule, file, line, message, severity="fail", rationale=None):
        self.findings.append(Finding(rule, severity, file, line, message, rationale))

    def query(self, name):
        return self.graph.execute(self.queries[name]).fetchall()

    def docs(self, *types):
        return [d for d in _get(self.corpus, "docs") if _get(d, "doc_type") in types]

    def roots(self):
        out = []
        for name, comp in sorted(_get(self.corpus, "components").items()):
            root = _get(comp, "root")
            if root is not None:
                out.append((name, comp, _get(root, "rel_path"), _get(root, "frontmatter")))
        return out


# --------------------------------------------------------------------------- rules


def _r001(ctx):
    for doc in ctx.docs(*_FM_TYPES):
        rel, fm = _get(doc, "rel_path"), _get(doc, "frontmatter")
        lines = ctx.lines(rel)
        for key in ("id", "title", "status", "owners"):
            if not fm.get(key):
                ctx.add("R-LINT-001", rel, 1, f"frontmatter lacks required field '{key}'")
        for key in _LIST_FIELDS:
            if key in fm and not isinstance(fm[key], list):
                ctx.add("R-LINT-001", rel, _key_line(lines, key), f"frontmatter field '{key}' must be a list")
        if "sealed" in fm and not isinstance(fm["sealed"], bool):
            ctx.add("R-LINT-001", rel, _key_line(lines, "sealed"), "frontmatter field 'sealed' must be a boolean")


def _r002(ctx):
    for doc in ctx.docs(*_FM_TYPES):
        rel, fm = _get(doc, "rel_path"), _get(doc, "frontmatter")
        if fm.get("status") != "ratified":
            continue
        lines = ctx.lines(rel)
        sec = _section(lines, "Open questions") or []
        filled = [no for no, text in sec if text.strip()]
        if filled:
            ctx.add("R-LINT-002", rel, filled[0], "status: ratified with a non-empty Open questions section")
        if not fm.get("last_ratified_commit"):
            ctx.add("R-LINT-002", rel, _key_line(lines, "status"), "status: ratified without last_ratified_commit")


def _r003(ctx):
    deprecated = {row[0]: row[1] for row in ctx.query("deprecated_status")}
    for src, etype, tgt in ctx.query("reference_edges"):
        if tgt not in deprecated:
            reason = "does not exist"
        elif deprecated[tgt]:
            reason = "is deprecated"
        else:
            continue
        rel = _comp_file(src)
        ctx.add("R-LINT-003", rel, _key_line(ctx.lines(rel), etype), f"{etype} references '{tgt}', which {reason}")
    id_index = _get(ctx.corpus, "id_index")
    for doc in ctx.docs("architecture"):
        rel = _get(doc, "rel_path")
        for tgt in _as_list(_get(doc, "frontmatter").get("depends_on")):
            target = id_index.get(tgt)
            if target is None:
                reason = "does not exist"
            elif _get(target, "frontmatter").get("status") == "deprecated":
                reason = "is deprecated"
            else:
                continue
            ctx.add(
                "R-LINT-003", rel, _key_line(ctx.lines(rel), "depends_on"),
                f"depends_on references '{tgt}', which {reason}",
            )


def _r004(ctx):
    for group in _cycle_groups(ctx.query("dependency_cycles")):
        rel = _comp_file(group[0])
        ctx.add("R-LINT-004", rel, _key_line(ctx.lines(rel), "depends_on"), f"depends_on cycle: {', '.join(group)}")
    arch = {_get(d, "doc_id"): d for d in ctx.docs("architecture")}
    adj = {i: _as_list(_get(d, "frontmatter").get("depends_on")) for i, d in arch.items()}
    reach = {s: _reach(adj, s) for s in adj}
    pairs = [(s, t) for s in adj for t in reach[s] if s in reach.get(t, set())]
    for group in _cycle_groups(pairs):
        rel = _get(arch[group[0]], "rel_path")
        ctx.add("R-LINT-004", rel, _key_line(ctx.lines(rel), "depends_on"), f"depends_on cycle: {', '.join(group)}")


def _r005_006(ctx):
    for _name, _comp, rel, fm in ctx.roots():
        lines = ctx.lines(rel)
        sealed = fm.get("sealed") is True
        if sealed and not fm.get("source_path"):
            ctx.add("R-LINT-005", rel, _key_line(lines, "sealed"), "sealed: true requires a source_path")
        if "source_path" in fm and not sealed:
            ctx.add("R-LINT-005", rel, _key_line(lines, "source_path"), "source_path is set but sealed is not true")
        if not sealed and not _as_list(fm.get("realizes")):
            ctx.add("R-LINT-006", rel, _key_line(lines, "realizes"), "non-sealed component has no realizes entries")


def _unit_ids(ctx, rule, sub, prefix):
    pattern = re.compile(rf"{prefix}-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{{3}}")
    seen: dict = {}
    for name, _comp, _rel_root, _fm in ctx.roots():
        base = ctx.repo_root / "specs" / "components" / name / sub
        for path in sorted(base.glob("*.md")):
            if path.name == "README.md":
                continue
            rel = _rel(ctx.repo_root, path)
            stem = path.stem
            lines = ctx.lines(rel)
            if not pattern.fullmatch(stem):
                ctx.add(rule, rel, 1, f"{rel}: filename is not a {prefix}-<comp>-NNN id")
            elif stem in seen:
                ctx.add(rule, rel, 1, f"{stem} is not unique (also {seen[stem]})")
            else:
                seen[stem] = rel
            heading = next((line for line in lines if line.startswith("# ")), "")
            if heading.strip() != f"# {stem}":
                ctx.add(rule, rel, 1, f"{rel}: heading must be '# {stem}'")
            if not _RFC2119.search("\n".join(lines)):
                ctx.add(rule, rel, 1, f"{stem} uses no RFC 2119 keyword")


def _r007(ctx):
    _unit_ids(ctx, "R-LINT-007", "requirements", "R")


def _r008(ctx):
    for rid, owner in ctx.query("uncovered_requirements"):
        rel = f"specs/components/{_slug(owner)}/requirements/{rid}.md"
        ctx.add("R-LINT-008", rel, 1, f"{rid} has no covering acceptance criterion")


def _covers_location(ctx, src, owner):
    if owner:
        rel = f"specs/components/{_slug(owner)}/acceptance/{src}.md"
        return rel, _first_line(ctx.lines(rel), lambda line: "Covers:" in line, 0)
    heading = re.compile(rf"###\s+{re.escape(src)}\b")
    for doc in ctx.docs("product"):
        rel = _get(doc, "rel_path")
        lines = ctx.lines(rel)
        head = next((i for i, line in enumerate(lines) if heading.match(line)), None)
        if head is not None:
            return rel, _first_line(lines, lambda line: "Covers:" in line, head)
    return "specs/product/", 1


def _r009(ctx):
    for src, tgt, owner in ctx.query("dangling_covers"):
        looks = "R-id" if tgt.startswith("R-") else "P-id" if tgt.startswith("P-") else None
        if looks:
            message = f"Covers: {tgt} does not resolve to a real {looks}"
        else:
            message = f"Covers: {tgt} is neither an R-id nor a P-id"
        rel, line = _covers_location(ctx, src, owner)
        ctx.add("R-LINT-009", rel, line, message)


def _r010(ctx):
    kind = re.compile(r"Kind:\s*(compiled|generated-test|llm-judge)\b")
    for doc in ctx.docs("component-acceptance"):
        rel, cid = _get(doc, "rel_path"), _get(doc, "doc_id")
        stripped = [line.strip() for line in ctx.lines(rel)]
        if not any(kind.match(s) for s in stripped):
            ctx.add("R-LINT-010", rel, 1, f"{cid} has no Kind: line (compiled, generated-test or llm-judge)")
        missing = [w for w in ("Given", "When", "Then") if not any(s.startswith(w) for s in stripped)]
        if missing:
            ctx.add(
                "R-LINT-010", rel, 1,
                f"{cid} lacks a complete Given/When/Then block (missing {', '.join(missing)})",
            )


def _definition_entries(lines):
    entries: list = []
    for no, text in _section(lines, "Definitions") or []:
        m = re.match(r"- \*\*(.+?)\*\*(.*)", text)
        if m:
            entries.append((no, m.group(1), [m.group(2)]))
        elif entries:
            entries[-1][2].append(text)
    return [(no, term, re.sub(r"^[\s—-]+", "", "\n".join(parts)).strip()) for no, term, parts in entries]


def _r011_015(ctx):
    glossary = _get(ctx.corpus, "glossary_defs")
    for _name, _comp, rel, _fm in ctx.roots():
        for no, term, text in _definition_entries(ctx.lines(rel)):
            gloss = glossary.get(term.lower())
            if gloss is None:
                continue
            ratio = _overlap(text, gloss)
            if ratio >= 0.8:
                ctx.add(
                    "R-LINT-011", rel, no,
                    f"Definitions entry '{term}' is a near-verbatim copy of the glossary's definition "
                    f"(token overlap {ratio:.2f}); only deltas belong here",
                )
            elif ctx.judge is None:
                ctx.add(
                    "R-LINT-015", rel, no,
                    f"R-LINT-015 skipped for '{term}': no model configured", severity="skipped",
                )
            else:
                verdict = ctx.judge(term, text, gloss)
                if verdict is None:
                    ctx.add(
                        "R-LINT-015", rel, no,
                        f"R-LINT-015 skipped for '{term}': the model could not judge", severity="skipped",
                    )
                elif verdict[0]:
                    ctx.add(
                        "R-LINT-015", rel, no,
                        f"Definitions entry '{term}' conflicts with the glossary's definition",
                        rationale=verdict[1],
                    )


def _r013(ctx):
    for doc in ctx.docs("var"):
        rel, vid = _get(doc, "rel_path"), _get(doc, "doc_id")
        lines = ctx.lines(rel)
        close = _fm_close(lines)
        fields: dict = {}
        for i in range(close + 1 if close else 0, len(lines)):
            s = re.sub(r"^[-*]\s+", "", lines[i].strip()).replace("*", "").replace("`", "")
            m = re.match(r"(\w+)\s*:\s*(.*)", s)
            if m:
                fields.setdefault(m.group(1).lower(), (i + 1, m.group(2).strip()))
        if fields.get("sensitivity", (0, ""))[1] != "secret":
            continue
        for key in ("example", "default"):
            if key in fields:
                ctx.add("R-LINT-013", rel, fields[key][0], f"{vid}: a secret var must not carry '{key}'")


def _r014(ctx):
    files = _get(ctx.corpus, "glossary_files")
    split = any(
        re.search(r"bounded[ -]context", _get(d, "body"), re.IGNORECASE) for d in ctx.docs("architecture")
    )
    if len(files) > 1 and not split:
        for path in sorted(files):
            rel = _rel(ctx.repo_root, path)
            if rel != "specs/glossary.md":
                ctx.add(
                    "R-LINT-014", rel, 1,
                    f"{rel} is a second glossary-like file with no architecture-level bounded-context split decision",
                )


def _r016(ctx):
    for name, _comp, _rel_root, _fm in ctx.roots():
        base = ctx.repo_root / "specs" / "components" / name
        files = [base / "constraints.md"]
        for sub in ("requirements", "interface", "acceptance"):
            files.extend(sorted((base / sub).rglob("*.md")))
        for path in files:
            if path.is_file() and path.name != "README.md":
                rel = _rel(ctx.repo_root, path)
                if _fm_close(ctx.lines(rel)):
                    ctx.add("R-LINT-016", rel, 1, f"{rel} carries a frontmatter block; only component.md has frontmatter")


def _r017(ctx):
    _unit_ids(ctx, "R-LINT-017", "interface/guarantees", "G")


def _r018(ctx):
    for src, tgt, gid, owner, listed in ctx.query("guarantee_references"):
        rel = _comp_file(src)
        line = _key_line(ctx.lines(rel), "depends_on_guarantees")
        if gid is None:
            ctx.add("R-LINT-018", rel, line, f"depends_on_guarantees references '{tgt}', which is not an existing G-id")
        elif not listed:
            ctx.add(
                "R-LINT-018", rel, line,
                f"depends_on_guarantees entry '{tgt}' belongs to {owner}, which depends_on does not list",
            )


def _r019(ctx):
    rels = {_get(d, "rel_path") for d in _get(ctx.corpus, "docs")}
    rels |= {_rel(ctx.repo_root, p) for p in _get(ctx.corpus, "glossary_files")}
    for rel in sorted(rels):
        for i, line in enumerate(ctx.lines(rel)):
            if line != line.rstrip():
                ctx.add("R-LINT-019", rel, i + 1, "line ends in trailing whitespace")


def _r024(ctx):
    for _name, _comp, rel, _fm in ctx.roots():
        for no, text in _section(ctx.lines(rel), "Purpose") or []:
            for m in re.finditer(r"\bD\d+\b", text):
                ctx.add("R-LINT-024", rel, no, f"Purpose cites decision {m.group(0)}; decision citations belong in Rationale")


def _r031(ctx):
    covered = {row[0] for row in ctx.query("covered_targets")}
    for name, comp, _rel_root, _fm in ctx.roots():
        cli = _get(comp, "interface_cli")
        if cli is None:
            continue
        ok = any(
            rid in covered and "interface/cli.md" in "\n".join(ctx.lines(_get(doc, "rel_path")))
            for rid, doc in _get(comp, "requirements").items()
        )
        if not ok:
            ctx.add(
                "R-LINT-031", _get(cli, "rel_path"), 1,
                f"comp-{name} has no requirement citing interface/cli.md that a criterion covers "
                f"(specs/architecture/acceptance-criteria.md)",
                severity="warn",
            )


def _r032(ctx):
    if not (ctx.repo_root / ".hotdocs-tool.json").exists():
        return
    tool_gen = _tool_root() / "gen"
    for name, _comp, rel, _fm in ctx.roots():
        if (tool_gen / name).is_dir():
            ctx.add("R-LINT-032", rel, 1, f"component '{name}' would shadow the tool's gen/{name}/")


def _r034(ctx):
    arch = ctx.repo_root / "specs" / "architecture"
    for _name, _comp, rel, fm in ctx.roots():
        lines = ctx.lines(rel)
        value = _key_value(lines, "assets")
        if value is None:
            continue
        line = _key_line(lines, "assets")
        items = _one_line_list(value)
        if items is None:
            ctx.add("R-LINT-034", rel, line, "assets must be a list of <kind>:<path> strings")
            continue
        deps = _as_list(fm.get("depends_on"))
        seen: set = set()
        for entry in items:
            kind, sep, path = entry.partition(":")
            if not sep or not _NAME.fullmatch(kind) or not path:
                ctx.add("R-LINT-034", rel, line, f"asset '{entry}' is not <kind>:<path>")
                continue
            if path.startswith("/") or "\\" in path:
                ctx.add("R-LINT-034", rel, line, f"asset '{entry}': path must be relative with / separators")
            if ".." in path.split("/"):
                ctx.add("R-LINT-034", rel, line, f"asset '{entry}': path contains ..")
            if path.endswith(".py"):
                ctx.add("R-LINT-034", rel, line, f"asset '{entry}': path ends in .py")
            if kind == "python":
                ctx.add("R-LINT-034", rel, line, f"asset '{entry}': python is never declared")
                continue
            if kind in seen:
                continue
            seen.add(kind)
            definition = arch / f"asset-kind-{kind}.md"
            adapter = Path("gen") / f"kind-{kind}" / f"kind_{kind.replace('-', '_')}.py"
            if not definition.is_file() and not _adapter_exists(ctx.repo_root, adapter):
                ctx.add(
                    "R-LINT-034", rel, line,
                    f"asset kind '{kind}' has no definition; run hotdocs kind new {kind}",
                )
            if definition.is_file():
                dlines = definition.read_text(encoding="utf-8").splitlines()
                for sname in _KIND_SECTIONS:
                    sec = _section(dlines, sname)
                    if sec is None:
                        ctx.add("R-LINT-034", rel, line, f"asset kind '{kind}' definition lacks section '{sname}'")
                    elif not any(text.strip() for _, text in sec):
                        ctx.add("R-LINT-034", rel, line, f"asset kind '{kind}' definition has empty section '{sname}'")
                if f"comp-kind-{kind}" not in deps:
                    ctx.add(
                        "R-LINT-034", rel, line,
                        f"asset kind '{kind}' is defined in this repository; depends_on must list comp-kind-{kind}",
                    )


def _r036(ctx):
    arch = ctx.repo_root / "specs" / "architecture"
    targets = [(rel, fm, True) for _n, _c, rel, fm in ctx.roots()]
    targets += [(_get(d, "rel_path"), _get(d, "frontmatter"), False) for d in ctx.docs("product")]
    for rel, fm, is_component in targets:
        lines = ctx.lines(rel)
        value = _key_value(lines, "drivers")
        if value is None:
            continue
        line = _key_line(lines, "drivers")
        items = _one_line_list(value)
        if items is None:
            ctx.add("R-LINT-036", rel, line, "drivers must be one line: [a, b]")
            continue
        deps = _as_list(fm.get("depends_on"))
        for item in items:
            if not _NAME.fullmatch(item):
                ctx.add("R-LINT-036", rel, line, f"driver '{item}' is not a driver name")
                continue
            definition = arch / f"test-driver-{item}.md"
            adapter = Path("gen") / f"driver-{item}" / f"driver_{item.replace('-', '_')}.py"
            if not definition.is_file() and not _adapter_exists(ctx.repo_root, adapter):
                ctx.add("R-LINT-036", rel, line, f"test driver '{item}' has no definition or adapter")
            if is_component and definition.is_file() and f"comp-driver-{item}" not in deps:
                ctx.add(
                    "R-LINT-036", rel, line,
                    f"test driver '{item}' is defined in this repository; depends_on must list comp-driver-{item}",
                )


def _r037(ctx):
    orphans = []
    base = ctx.repo_root / "specs" / "components"
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        if d.is_dir() and not (d / "component.md").exists() and any(p.is_file() for p in d.rglob("*")):
            prefix = f"specs/components/{d.name}/"
            orphans.append(prefix)
            ctx.add("R-LINT-037", prefix, 1, f"{prefix} has no component.md")
    return orphans


_RULES = (
    _r001, _r002, _r003, _r004, _r005_006, _r007, _r008, _r009, _r010, _r011_015,
    _r013, _r014, _r016, _r017, _r018, _r019, _r024, _r031, _r032, _r034, _r036,
)


# --------------------------------------------------------------------------- library


def _in_paths(file, paths, repo_root) -> bool:
    if paths is None:
        return True
    target = (repo_root / file).resolve()
    for p in paths:
        base = (repo_root / p).resolve()
        if target == base or base in target.parents:
            return True
    return False


def lint(paths, repo_root, strict=False, judge=None) -> LintReport:
    repo_root = Path(repo_root)
    corpus = _load_dep(repo_root, "corpus-loader").load_corpus(repo_root)
    gqe = _load_dep(repo_root, "graph-query-engine")
    text = (Path(__file__).parent / "sql" / "rules.sql").read_text(encoding="utf-8")
    queries = {_get(s, "name"): _get(s, "sql") for s in gqe.split_sql(text)}
    ctx = _Ctx(repo_root, corpus, queries, judge)
    for rule in _RULES:
        rule(ctx)
    orphans = _r037(ctx)
    findings = list(ctx.findings)
    for slug in ("citation-checker", "size-checker"):
        for item in _load_dep(repo_root, slug).check(repo_root):
            findings.append(
                Finding(
                    _get(item, "rule_id"), _get(item, "severity"), _get(item, "file"),
                    _get(item, "line"), _get(item, "message"),
                )
            )
    kept = [
        f for f in findings
        if _in_paths(f.file, paths, repo_root)
        and (f.rule_id == "R-LINT-037" or not any(str(f.file).startswith(o) for o in orphans))
    ]
    return LintReport(kept, strict)


# --------------------------------------------------------------------------- CLI


def _usage_error(cause) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _text(report: LintReport) -> str:
    out = []
    for f in report.findings:
        out.append(f"{f.file}:{f.line}: {f.severity}: {f.rule_id}: {f.message}")
        if f.rationale is not None:
            out.append(f"    rationale: {f.rationale}")
    out.append(
        f"{report.hard_failures} hard failure(s), {report.warnings} warning(s), {report.skipped} skipped"
    )
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    fmt, strict, root, paths = "text", False, None, []
    i = 0
    while i < len(argv):
        tok = argv[i]
        name, eq, value = tok.partition("=")
        if name in ("--format", "--repo-root"):
            if not eq:
                if i + 1 >= len(argv):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = argv[i]
            if name == "--format":
                fmt = value
            else:
                root = value
        elif tok == "--strict":
            strict = True
        elif tok.startswith("-"):
            return _usage_error(f"unknown argument {tok}")
        else:
            paths.append(tok)
        i += 1
    if fmt not in ("json", "text"):
        return _usage_error(f"--format must be json or text, not {fmt!r}")
    if root is None:
        proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if proc.returncode != 0:
            return _usage_error("not in a git repository; pass --repo-root")
        root = proc.stdout.strip()
    repo_root = Path(root)
    if not repo_root.is_dir():
        return _usage_error(f"cannot read --repo-root {root}")
    targets = [Path(p) for p in paths]
    for p in targets:
        if not (repo_root / p).exists():
            return _usage_error(f"cannot read {p}")
    report = lint(targets or None, repo_root, strict=strict)
    if fmt == "json":
        print(json.dumps(report.to_json(), indent=2))
    else:
        print(_text(report))
    return 1 if report.hard_failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
