"""Impact analyzer: computes the blast radius of a set of changed spec ids."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

USAGE = "usage: hotdocs impact --changed <spec-id>... [--repo-root=<dir>] [--format=json|text]"

_DOC_DIRS = ("product", "architecture", "vars", "decisions")


@dataclass
class ImpactedComponent:
    component_id: str
    reason: str
    via: str | None = None
    guarantee_ids: list[str] | None = None

    def __getitem__(self, key):
        return getattr(self, key)

    def to_dict(self) -> dict:
        d = {"component_id": self.component_id, "reason": self.reason, "via": self.via}
        if self.reason == "transitive-guarantee":
            d["guarantee_ids"] = list(self.guarantee_ids)
        return d


@dataclass
class BlastRadiusReport:
    impacted: list = field(default_factory=list)
    precondition_error: str | None = None

    def __getitem__(self, key):
        return getattr(self, key)

    def to_dict(self) -> dict:
        return {
            "impacted": [e.to_dict() for e in self.impacted],
            "precondition_error": self.precondition_error,
        }


def _get(obj, key):
    if isinstance(obj, dict):
        return obj[key]
    return getattr(obj, key)


# ---------------------------------------------------------------- dependency


def _dep_dir(repo_root: Path, slug: str) -> Path:
    d = Path(repo_root) / "gen" / slug
    if d.is_dir():
        return d
    here = Path(__file__).resolve()
    tool_root = next(p.parent for p in here.parents if p.name == "gen")
    return tool_root / "gen" / slug


def _load_spec_linter(repo_root: Path):
    d = _dep_dir(repo_root, "spec-linter")
    pkg_init = d / "spec_linter" / "__init__.py"
    if pkg_init.is_file():
        spec = importlib.util.spec_from_file_location(
            "spec_linter", pkg_init, submodule_search_locations=[str(pkg_init.parent)]
        )
    else:
        spec = importlib.util.spec_from_file_location("spec_linter", d / "spec_linter.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- corpus


def _strip_quotes(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def _frontmatter(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    fm: dict = {}
    if not lines or lines[0].strip() != "---":
        return fm
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            fm[key.strip()] = [_strip_quotes(v) for v in value[1:-1].split(",") if v.strip()]
        else:
            fm[key.strip()] = _strip_quotes(value)
    return fm


def _as_list(value) -> list[str]:
    if isinstance(value, list):
        return value
    return [value] if value else []


def _scan(root: Path):
    comps: dict[str, dict] = {}
    base = root / "specs" / "components"
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        cm = d / "component.md"
        if not cm.is_file():
            continue
        fm = _frontmatter(cm)
        cid = fm.get("id") or f"comp-{d.name}"
        comps[cid] = {
            "slug": d.name,
            "depends_on": _as_list(fm.get("depends_on")),
            "depends_on_guarantees": _as_list(fm.get("depends_on_guarantees")),
            "uses_var": _as_list(fm.get("uses_var")),
            "realizes": _as_list(fm.get("realizes")),
        }
    docs: dict[str, str] = {}
    for kind in _DOC_DIRS:
        dd = root / "specs" / kind
        for p in sorted(dd.glob("*.md")) if dd.is_dir() else []:
            if p.name == "README.md":
                continue
            doc_id = _frontmatter(p).get("id")
            if doc_id:
                docs[doc_id] = kind
    return comps, docs


def _holder(root: Path, comps: dict, cid: str) -> str | None:
    sub = "requirements" if cid.startswith("R-") else "acceptance"
    for comp_id in sorted(comps):
        if (root / "specs" / "components" / comps[comp_id]["slug"] / sub / f"{cid}.md").is_file():
            return comp_id
    return None


# ---------------------------------------------------------------- git


def _git(root: Path, *args) -> bytes | None:
    r = subprocess.run(["git", *args], cwd=str(root), capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _prior_commit(root: Path) -> str | None:
    out = _git(root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    if out and out.strip():
        branch = out.decode().strip()
    elif _git(root, "rev-parse", "--verify", "-q", "refs/heads/main") is not None:
        branch = "refs/heads/main"
    elif _git(root, "rev-parse", "--verify", "-q", "refs/heads/master") is not None:
        branch = "refs/heads/master"
    else:
        return None
    mb = _git(root, "merge-base", "HEAD", branch)
    return mb.decode().strip() if mb else None


def _prior_files(root: Path, commit: str | None, rel_dir: str) -> set[str]:
    if commit is None:
        return set()
    out = _git(root, "ls-tree", "-r", "-z", "--name-only", commit, "--", rel_dir)
    if not out:
        return set()
    return {p.decode() for p in out.split(b"\0") if p}


def _changed_files(root: Path, commit: str | None, rels: set[str]) -> set[str]:
    changed = set()
    for rel in sorted(rels):
        p = root / rel
        cur = p.read_bytes() if p.is_file() else None
        old = _git(root, "show", f"{commit}:./{rel}") if commit else None
        if cur != old:
            changed.add(rel)
    return changed


def _interface_changes(root: Path, commit: str | None, slug: str):
    iface = f"specs/components/{slug}/interface"
    working = {
        p.relative_to(root).as_posix() for p in (root / iface).rglob("*") if p.is_file()
    }
    all_files = working | _prior_files(root, commit, iface)
    data_prefix = iface + "/data/"
    type_rels = {
        r
        for r in all_files
        if r in (iface + "/cli.md", iface + "/library.md") or r.startswith(data_prefix)
    }
    g_prefix = iface + "/guarantees/"
    g_rels = set()
    for r in all_files:
        rest = r[len(g_prefix):] if r.startswith(g_prefix) else None
        if rest and "/" not in rest and rest.startswith("G-") and rest.endswith(".md"):
            g_rels.add(r)
    interface_changed = bool(_changed_files(root, commit, type_rels))
    changed_g = sorted(Path(r).stem for r in _changed_files(root, commit, g_rels))
    owned = {Path(r).stem for r in g_rels}
    return interface_changed, changed_g, owned


# ---------------------------------------------------------------- library


def compute_blast_radius(changed_ids: list[str], repo_root: Path) -> BlastRadiusReport:
    root = Path(repo_root)
    linter = _load_spec_linter(root)
    lint_report = linter.lint(None, root)
    fails = [f for f in _get(lint_report, "findings") if _get(f, "severity") == "fail"]
    if fails:
        first = fails[0]
        return BlastRadiusReport(
            impacted=[],
            precondition_error=(
                f"corpus did not pass spec-linter cleanly: {len(fails)} fail-severity "
                f"finding(s); first {_get(first, 'rule_id')} at {_get(first, 'file')}:"
                f"{_get(first, 'line')}: {_get(first, 'message')}"
            ),
        )

    comps, docs = _scan(root)
    changed_comps: set[str] = set()
    qualified: set[str] = set()
    changed_vars: set[str] = set()
    changed_caps: set[str] = set()
    for cid in changed_ids:
        if ":" in cid:
            qualified.add(cid)
        elif cid in comps:
            changed_comps.add(cid)
        elif cid.startswith(("R-", "AC-")):
            holder = _holder(root, comps, cid)
            if holder is not None:
                changed_comps.add(holder)
        elif docs.get(cid) == "vars":
            changed_vars.add(cid)
        elif docs.get(cid) == "product":
            changed_caps.add(cid)

    entries: dict[str, ImpactedComponent] = {
        c: ImpactedComponent(c, "direct", None) for c in changed_comps
    }

    def add(cid: str, reason: str, via: str, gids: list[str] | None = None) -> None:
        if cid not in entries:
            entries[cid] = ImpactedComponent(cid, reason, via, gids)

    commit = _prior_commit(root) if changed_comps else None
    ordered = sorted(comps)
    for up in sorted(changed_comps | qualified):
        dependents = [c for c in ordered if up in comps[c]["depends_on"]]
        if up in qualified:
            for d in dependents:
                add(d, "transitive-interface", up)
            continue
        interface_changed, changed_g, owned = _interface_changes(root, commit, comps[up]["slug"])
        if interface_changed:
            for d in dependents:
                add(d, "transitive-interface", up)
        if changed_g:
            for d in dependents:
                declared = {g for g in comps[d]["depends_on_guarantees"] if g in owned}
                if declared:
                    hit = sorted(declared & set(changed_g))
                    if hit:
                        add(d, "transitive-guarantee", up, hit)
                else:
                    add(d, "transitive-guarantee", up, list(changed_g))
    for v in sorted(changed_vars):
        for c in ordered:
            if v in comps[c]["uses_var"]:
                add(c, "transitive-var", v)
    for p in sorted(changed_caps):
        for c in ordered:
            if p in comps[c]["realizes"]:
                add(c, "transitive-capability", p)

    direct = sorted((e for e in entries.values() if e.reason == "direct"), key=lambda e: e.component_id)
    rest = sorted((e for e in entries.values() if e.reason != "direct"), key=lambda e: e.component_id)
    return BlastRadiusReport(impacted=direct + rest, precondition_error=None)


# ---------------------------------------------------------------- CLI


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _known_ids(root: Path) -> set[str]:
    comps, docs = _scan(root)
    known = set(comps) | set(docs)
    for comp in comps.values():
        cdir = root / "specs" / "components" / comp["slug"]
        for sub, pattern in (
            ("requirements", "R-*.md"),
            ("acceptance", "AC-*.md"),
            ("interface/guarantees", "G-*.md"),
        ):
            known |= {p.stem for p in (cdir / sub).glob(pattern) if p.is_file()}
    return known


def _default_repo_root() -> Path:
    out = _git(Path.cwd(), "rev-parse", "--show-toplevel")
    return Path(out.decode().strip()) if out else Path.cwd()


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    changed: list[str] = []
    repo_root: str | None = None
    fmt = "text"
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--changed" or tok.startswith("--changed="):
            if tok == "--changed" and i + 1 >= len(args):
                return _usage_error("--changed needs a value")
            if tok.startswith("--changed="):
                changed.append(tok[len("--changed="):])
            i += 1
            while i < len(args) and not args[i].startswith("-"):
                changed.append(args[i])
                i += 1
            continue
        if tok in ("--repo-root", "--format"):
            if i + 1 >= len(args):
                return _usage_error(f"{tok} needs a value")
            name, value = tok, args[i + 1]
            i += 2
        elif tok.startswith("--repo-root=") or tok.startswith("--format="):
            name, value = tok.split("=", 1)
            i += 1
        else:
            return _usage_error(f"unknown argument '{tok}'")
        if name == "--repo-root":
            repo_root = value
        else:
            if value not in ("json", "text"):
                return _usage_error(f"--format must be json or text, not '{value}'")
            fmt = value
    if not changed:
        return _usage_error("--changed needs at least one spec id")

    root = Path(repo_root) if repo_root is not None else _default_repo_root()
    known = _known_ids(root)
    for cid in changed:
        if ":" not in cid and cid not in known:
            return _usage_error(f"unknown spec id '{cid}'")

    report = compute_blast_radius(changed, root)
    if fmt == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif report.precondition_error is not None:
        print(f"precondition error: {report.precondition_error}")
    elif not report.impacted:
        print("no components impacted")
    else:
        for e in report.impacted:
            parts = [e.component_id, e.reason]
            if e.via is not None:
                parts.append(f"via {e.via}")
            if e.reason == "transitive-guarantee":
                parts.append(",".join(e.guarantee_ids))
            print("\t".join(parts))
    return 1 if report.precondition_error is not None else 0


if __name__ == "__main__":
    sys.exit(main())
