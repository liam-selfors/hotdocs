"""Provenance checker: decides whether a committed provenance manifest proves
a component was already verified against the current spec state."""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)

_ENV_IGNORED = ("versions", "lockfile_sha256", "adapter_sha256")
_MISSING = object()

_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path", "source_hash",
    "verifier_version", "characterization", "written_at",
}
_CHAR_KEYS = {"overall", "criteria_passed", "criteria_total"}
_COMPONENT_ID_RE = r"comp-[a-z0-9]+(-[a-z0-9]+)*"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_SOURCE_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"
_WRITTEN_AT_RE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"


class ProvenanceCheckResult(dict):
    """A dict that also exposes its keys as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


@dataclass
class ProvenanceKey:
    spec_bundle_hash: str
    spec_bundle_parts: dict
    gate_versions: dict
    assets: list
    drivers: list


@dataclass
class SealedKey:
    owners: list
    source_path: str
    source_hash: str
    verifier_version: str


# ---------------------------------------------------------------- helpers


def _slug(component_id):
    return component_id[5:] if component_id.startswith("comp-") else component_id


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _tool_root():
    here = Path(__file__).resolve()
    return next(p.parent for p in here.parents if p.name == "gen")


def _dep_dir(slug, repo_root):
    if slug == "criterion-compiler":
        rel = Path("pipeline", "criterion-compiler")
    else:
        rel = Path("gen", slug)
    d = Path(repo_root) / rel
    if not d.is_dir():
        d = _tool_root() / rel
    return d


def _load(slug, repo_root):
    d = _dep_dir(slug, repo_root)
    name = slug.replace("-", "_")
    path = d / f"{name}.py"
    locations = None
    if not path.is_file():
        path = d / name / "__init__.py"
        locations = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        name, path, submodule_search_locations=locations
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _frontmatter(text):
    lines = text.splitlines()
    marks = [i for i, line in enumerate(lines) if line.strip() == "---"]
    if len(marks) < 2:
        return ""
    return "\n".join(lines[marks[0] + 1:marks[1]])


def _component_md(slug, repo_root):
    return Path(repo_root) / "specs" / "components" / slug / "component.md"


def _sealed_frontmatter(slug, repo_root):
    path = _component_md(slug, repo_root)
    if not path.is_file():
        return None
    fm = _frontmatter(path.read_text(encoding="utf-8"))
    if not any(line.strip() == "sealed: true" for line in fm.splitlines()):
        return None
    return fm


def _deps_from_text(text):
    data = yaml.safe_load(_frontmatter(text))
    deps = data.get("depends_on") if isinstance(data, dict) else None
    return set(deps or [])


def _current_depends_on(slug, repo_root):
    path = _component_md(slug, repo_root)
    if not path.is_file():
        return set()
    return _deps_from_text(path.read_text(encoding="utf-8"))


def _git(repo_root, *args):
    try:
        proc = subprocess.run(
            ["git", *args], cwd=str(repo_root), capture_output=True,
            text=True, encoding="utf-8", errors="replace",
        )
    except OSError:
        return 1, ""
    return proc.returncode, proc.stdout


def _manifest_commit(repo_root, slug):
    rel = f"gen/{slug}/.provenance.json"
    if _git(repo_root, "rev-parse", "--git-dir")[0] != 0:
        return None, "not a git repository"
    if (_git(repo_root, "ls-files", "--error-unmatch", "--", rel)[0] != 0
            or _git(repo_root, "diff", "--quiet", "HEAD", "--", rel)[0] != 0):
        return None, "manifest not committed"
    code, out = _git(repo_root, "log", "-1", "--format=%H", "--", rel)
    commit = out.strip()
    if code != 0 or not commit:
        return None, "manifest not committed"
    return commit, None


def _spec_unchanged(repo_root, slug, commit, deps):
    paths = [
        f"specs/components/{slug}/",
        "specs/architecture/",
        "specs/asset-kinds/",
        "specs/glossary.md",
    ]
    excludes = []
    for dep in sorted(deps):
        dep_slug = _slug(dep)
        paths.append(f"specs/components/{dep_slug}/interface/")
        paths.append(f"gen/{dep_slug}/")
        excludes.append(f":(exclude)gen/{dep_slug}/.provenance.json")
    code, _ = _git(repo_root, "diff", "--quiet", commit, "--", *paths, *excludes)
    return code == 0


def _current_environment(component_id, repo_root):
    """Return (ok, failure_message, assets, drivers)."""
    if _sealed_frontmatter(_slug(component_id), repo_root) is not None:
        return True, None, [], []
    run_environment = _load("run-environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    ok = _get(env, "ok")
    failure = _get(env, "failure_message")
    assets = list(_get(env, "assets") or [])
    drivers = list(_get(env, "drivers") or [])
    close = getattr(env, "close", None)
    if callable(close):
        close()
    return ok, failure, assets, drivers


def _relaxed_equal(m_list, c_list):
    if len(m_list) != len(c_list):
        return False
    for m, c in zip(m_list, c_list):
        if not isinstance(m, dict) or set(m) != set(c):
            return False
        if any(m[k] != c[k] for k in c if k not in _ENV_IGNORED):
            return False
    return True


def _write_value(value):
    return value if isinstance(value, str) else json.dumps(value)


def _entry_changes(label, m, c):
    lines = []
    if m.get("adapter_sha256") != c.get("adapter_sha256"):
        lines.append(f"{label}: adapter changed")
    if m.get("lockfile_sha256") != c.get("lockfile_sha256"):
        lines.append(f"{label}: lockfile changed")
    mv = m.get("versions")
    cv = c.get("versions")
    mv = mv if isinstance(mv, dict) else {}
    cv = cv if isinstance(cv, dict) else {}
    for k in sorted(set(mv) | set(cv)):
        old = mv.get(k, _MISSING)
        new = cv.get(k, _MISSING)
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                if name not in old:
                    lines.append(f"{label}: {name} added ({_write_value(new[name])})")
                elif name not in new:
                    lines.append(f"{label}: {name} removed ({_write_value(old[name])})")
                elif old[name] != new[name]:
                    lines.append(
                        f"{label}: {name} {_write_value(old[name])} -> {_write_value(new[name])}"
                    )
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {k} {old} -> {new}")
        else:
            lines.append(f"{label}: {k} changed")
    return lines


def _environment_changes(m_assets, c_assets, m_drivers, c_drivers):
    lines = []
    for m, c in zip(m_assets, c_assets):
        label = c["kind"] if c["path"] == "." else c["path"]
        lines.extend(_entry_changes(label, m, c))
    for m, c in zip(m_drivers, c_drivers):
        lines.extend(_entry_changes(c["name"], m, c))
    return lines


def _environment_check(manifest, component_id, repo_root):
    """Return (reason or None, environment_error, environment_changes)."""
    ok, failure, assets, drivers = _current_environment(component_id, repo_root)
    if not ok:
        return "environment unavailable", failure, []
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    if m_assets != assets:
        reason = "assets differ"
    elif m_drivers != drivers:
        reason = "drivers differ"
    else:
        return None, None, []
    if _relaxed_equal(m_assets, assets) and _relaxed_equal(m_drivers, drivers):
        return "environment differs", None, _environment_changes(
            m_assets, assets, m_drivers, drivers
        )
    return reason, None, []


def _parts_test(manifest, parts):
    if parts is None:
        return False
    recorded = manifest.get("spec_bundle_parts")
    return (
        isinstance(recorded, dict)
        and recorded.get("spec") == _get(parts, "spec")
        and recorded.get("dependency_code") != _get(parts, "dependency_code")
    )


def _miss(reason, code_changes=None, notes=None, environment_changes=None,
          environment_error=None):
    return ProvenanceCheckResult(
        hit=False,
        reason=reason,
        verification_report=None,
        license_scan=None,
        secret_scan=None,
        environment_changes=environment_changes or [],
        environment_error=environment_error,
        code_changes=code_changes or [],
        notes=notes or [],
    )


def _trust_judge():
    value = os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "")
    return value.strip().lower() != "false"


# ---------------------------------------------------------------- library


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load("spec-bundle-assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts") or {})
    compiler = getattr(_load("criterion-compiler", repo_root), "GATE_VERSION")
    generated_test = getattr(_load("test-author", repo_root), "GATE_VERSION")
    verifier = getattr(_load("verifier-orchestrator", repo_root), "GATE_VERSION")
    license_scanner = _load("license-scanner", repo_root).gate_version(repo_root)
    secret_scanner = _load("secret-scanner", repo_root).gate_version(repo_root)
    generator = _load("generator", repo_root)
    generator_version = (
        f"{getattr(generator, 'GATE_VERSION')}+{getattr(generator, 'PROMPT_VERSION')}"
    )
    _, _, assets, drivers = _current_environment(component_id, repo_root)
    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions={
            "compiler": compiler,
            "generated_test": generated_test,
            "verifier": verifier,
            "license_scanner": license_scanner,
            "secret_scanner": secret_scanner,
            "generator": generator_version,
        },
        assets=assets,
        drivers=drivers,
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,
                     spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    gen_manifest = repo_root / "gen" / slug / ".provenance.json"
    if not gen_manifest.is_file():
        return _miss("no manifest")
    raw = gen_manifest.read_bytes()
    manifest = json.loads(raw)

    recorded_code = manifest.get("code_files")
    has_code = isinstance(recorded_code, dict)
    code_changes = []
    if has_code:
        writer = _load("provenance-writer", repo_root)
        current_code = dict(writer.code_files(component_id, repo_root))
        code_changes = sorted(
            path for path in set(recorded_code) | set(current_code)
            if recorded_code.get(path) != current_code.get(path)
        )

    m_gates = manifest.get("gate_versions") or {}
    gate_diff = [
        k for k in sorted(set(m_gates) | set(gate_versions))
        if m_gates.get(k) != gate_versions.get(k)
    ]
    gates_allowed = "generator" not in gate_diff

    env_cache = []

    def env():
        if not env_cache:
            env_cache.append(_environment_check(manifest, component_id, repo_root))
        return env_cache[0]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        if (gates_allowed and _parts_test(manifest, spec_bundle_parts)
                and env()[0] is None):
            return _miss("dependency code differs", code_changes)
        notes = []
        reason = "spec_bundle_hash differs"
        commit, why = _manifest_commit(repo_root, slug)
        current_deps = _current_depends_on(slug, repo_root)
        recorded_deps = None
        if "depends_on" in manifest:
            recorded_deps = set(manifest["depends_on"] or [])
        elif commit is None:
            notes = [f"couldn't compare depends_on: {why}"]
        else:
            code, text = _git(
                repo_root, "show", f"{commit}:specs/components/{slug}/component.md"
            )
            if code != 0:
                notes = [f"couldn't compare depends_on: spec not available at {commit[:8]}"]
            else:
                recorded_deps = _deps_from_text(text)
        if recorded_deps is not None and recorded_deps != current_deps:
            reason = "depends_on changed"
        elif (commit is not None and gates_allowed
              and _spec_unchanged(repo_root, slug, commit, current_deps)
              and env()[0] in (None, "environment differs")):
            reason = "hash formula differs"
        return _miss(reason, code_changes, notes)

    if gate_diff:
        return _miss("gates differ" if gates_allowed else "gate_versions differ",
                     code_changes)

    env_reason, env_error, env_changes = env()
    if env_reason is not None:
        return _miss(env_reason, code_changes, environment_changes=env_changes,
                     environment_error=env_error)

    if not has_code:
        return _miss("hash formula differs", code_changes)
    if any(path.startswith("gen/") for path in code_changes):
        return _miss("code differs", code_changes)
    if code_changes:
        return _miss("tests differ", code_changes)
    ver_manifest = repo_root / "verification" / slug / ".provenance.json"
    if not ver_manifest.is_file() or ver_manifest.read_bytes() != raw:
        return _miss("records differ", code_changes)

    report = manifest.get("verification_report")
    criteria = (report or {}).get("criteria") or []
    has_judge = any(c.get("kind") == "llm-judge" for c in criteria)
    if has_judge and not _trust_judge():
        return _miss("llm-judge results not trusted", code_changes)

    return ProvenanceCheckResult(
        hit=True,
        reason=None,
        verification_report=report,
        license_scan=manifest.get("license_scan"),
        secret_scan=manifest.get("secret_scan"),
        environment_changes=[],
        environment_error=None,
        code_changes=code_changes,
        notes=[],
    )


def _frontmatter_value(fm, key):
    prefix = f"{key}:"
    for line in fm.splitlines():
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    raise ValueError(f"component.md frontmatter has no {key} line")


def _valid_owners(owners):
    return (
        isinstance(owners, list)
        and len(owners) > 0
        and all(_matches(_OWNER_RE, o) for o in owners)
    )


def _valid_source_path(source_path):
    return _matches(_SOURCE_PATH_RE, source_path) and source_path.split("/")[0] != "gen"


def _source_hash(base):
    files = []
    if base.is_dir():
        for root, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in filenames:
                if name == ".sealed-provenance.json":
                    continue
                full = Path(root) / name
                files.append((full.relative_to(base).as_posix(), full))
    digest = hashlib.sha256()
    for rel, full in sorted(files):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(full.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    fm = _sealed_frontmatter(_slug(component_id), repo_root)
    if fm is None:
        return None
    owners_text = _frontmatter_value(fm, "owners")
    if not (owners_text.startswith("[") and owners_text.endswith("]")):
        raise ValueError(f"invalid owners: {owners_text}")
    owners = [item.strip() for item in owners_text[1:-1].split(",")]
    if not _valid_owners(owners):
        raise ValueError(f"invalid owners: {owners_text}")
    source_path = _frontmatter_value(fm, "source_path")
    if not _valid_source_path(source_path):
        raise ValueError(f"invalid source_path: {source_path}")
    verifier = getattr(_load("verifier-orchestrator", repo_root), "GATE_VERSION")
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=_source_hash(repo_root / source_path),
        verifier_version=verifier,
    )


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_sealed_manifest(data):
    if not isinstance(data, dict) or set(data) != _SEALED_KEYS:
        return False
    char = data["characterization"]
    if not isinstance(char, dict) or set(char) != _CHAR_KEYS:
        return False
    passed = char["criteria_passed"]
    total = char["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        return False
    if char["overall"] == "pass":
        if not (total >= 1 and passed == total):
            return False
    elif char["overall"] != "fail":
        return False
    return (
        data["kind"] == "sealed-provenance"
        and _is_int(data["version"]) and data["version"] == 1
        and _matches(_COMPONENT_ID_RE, data["component_id"])
        and _valid_owners(data["owners"])
        and _valid_source_path(data["source_path"])
        and _matches(_SOURCE_HASH_RE, data["source_hash"])
        and _matches(_VERIFIER_RE, data["verifier_version"])
        and _matches(_WRITTEN_AT_RE, data["written_at"])
    )


def _sealed_miss(reason, sealed=True):
    return {
        "hit": False,
        "sealed": sealed,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }


def check_sealed_provenance(component_id, repo_root):
    repo_root = Path(repo_root)
    key = current_sealed_key(component_id, repo_root)
    if key is None:
        return _sealed_miss("not_sealed", sealed=False)
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_miss("manifest_missing")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_miss("manifest_invalid")
    if not _valid_sealed_manifest(data):
        return _sealed_miss("manifest_invalid")
    if (data["component_id"] != "comp-" + _slug(component_id)
            or data["source_path"] != key.source_path):
        return _sealed_miss("component_mismatch")
    if data["source_hash"] != key.source_hash:
        return _sealed_miss("source_changed")
    if data["owners"] != key.owners:
        return _sealed_miss("owners_changed")
    if data["verifier_version"] != key.verifier_version:
        return _sealed_miss("verifier_changed")
    if data["characterization"]["overall"] != "pass":
        return _sealed_miss("characterization_failed")
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": data["characterization"]["overall"]},
        "license_scan": None,
        "secret_scan": None,
        "owners": data["owners"],
        "source_hash": data["source_hash"],
        "written_at": data["written_at"],
    }


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    if not argv or argv[0] != "check":
        return _usage_error("expected subcommand 'check'")
    flags = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")
    values = {}
    component = None
    rest = argv[1:]
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--"):
            name, eq, value = token.partition("=")
            if name not in flags:
                return _usage_error(f"unknown argument: {token}")
            if not eq:
                if i + 1 >= len(rest):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = rest[i]
            values[name] = value
        elif component is None:
            component = token
        else:
            return _usage_error(f"unknown argument: {token}")
        i += 1

    if component is None:
        return _usage_error("missing <component-id>")
    if not re.fullmatch(r"(comp-)?[a-z0-9]+(-[a-z0-9]+)*", component):
        return _usage_error(f"invalid component id: {component}")
    spec_hash = values.get("--spec-bundle-hash")
    if spec_hash is None:
        return _usage_error("missing --spec-bundle-hash")
    if not re.fullmatch(r"sha256:[0-9a-f]+", spec_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_hash}")
    gates_text = values.get("--gate-versions")
    if gates_text is None:
        return _usage_error("missing --gate-versions")
    try:
        gates = json.loads(gates_text)
    except ValueError:
        return _usage_error("--gate-versions is not JSON")
    if not isinstance(gates, dict) or not all(isinstance(v, str) for v in gates.values()):
        return _usage_error("--gate-versions must be a JSON object of strings")
    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")
    repo_root = Path(values.get("--repo-root", "."))

    result = check_provenance(component, spec_hash, gates, repo_root)
    if fmt == "json":
        print(json.dumps(result))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component}")
    return 0
