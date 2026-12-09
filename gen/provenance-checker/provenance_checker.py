"""Provenance checker: decides whether a committed provenance manifest
proves a component was already verified against the current spec state."""

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)

_FLAGS = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")
_COMPONENT_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_HASH_RE = r"sha256:[0-9a-f]+"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_SOURCE_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"
_WRITTEN_AT_RE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path",
    "source_hash", "verifier_version", "characterization", "written_at",
}
_CHAR_KEYS = {"overall", "criteria_passed", "criteria_total"}
_ENV_KEYS = ("versions", "lockfile_sha256", "adapter_sha256")
_MISSING = object()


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


class ProvenanceCheckResult(dict):
    """A dict that also exposes its keys as attributes."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


# ---------------------------------------------------------------- helpers

def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _slug(component_id):
    return component_id[5:] if component_id.startswith("comp-") else component_id


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load(slug, rel, repo_root):
    directory = repo_root / rel
    if not directory.is_dir():
        directory = _tool_root() / rel
    name = slug.replace("-", "_")
    file = directory / f"{name}.py"
    search = None
    if not file.is_file():
        file = directory / name / "__init__.py"
        search = [str(file.parent)]
    spec = importlib.util.spec_from_file_location(
        name, file, submodule_search_locations=search)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _load_gen(slug, repo_root):
    return _load(slug, f"gen/{slug}", repo_root)


def _frontmatter(slug, repo_root):
    path = repo_root / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    result = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        result.append(line)
    return result


def _field(lines, key):
    for line in lines:
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return None


def _is_sealed(lines):
    return lines is not None and any(line.strip() == "sealed: true" for line in lines)


def _match(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_owners(value):
    return (isinstance(value, list) and len(value) > 0
            and all(_match(o, _OWNER_RE) for o in value))


def _valid_source_path(value):
    return _match(value, _SOURCE_PATH_RE) and value.split("/")[0] != "gen"


def _as_list(value):
    return [] if value is None else value


def _as_obj(value):
    return value if isinstance(value, dict) else {}


def _fmt(value):
    return value if isinstance(value, str) else json.dumps(value)


# ---------------------------------------------------------------- environment

def _current_environment(component_id, repo_root):
    if _is_sealed(_frontmatter(_slug(component_id), repo_root)):
        return True, None, [], []
    module = _load_gen("run-environment", repo_root)
    env = module.prepare(component_id, repo_root)
    close = _get(env, "close")
    if close is not None:
        close()
    return (bool(_get(env, "ok")), _get(env, "failure_message"),
            list(_get(env, "assets") or []), list(_get(env, "drivers") or []))


def _env_similar(manifest_list, current_list):
    if len(manifest_list) != len(current_list):
        return False
    for m, c in zip(manifest_list, current_list):
        if not isinstance(m, dict) or set(m) != set(c):
            return False
        if any(m[k] != c[k] for k in c if k not in _ENV_KEYS):
            return False
    return True


def _entry_changes(label, m, c):
    out = []
    if m.get("adapter_sha256") != c.get("adapter_sha256"):
        out.append(f"{label}: adapter changed")
    if m.get("lockfile_sha256") != c.get("lockfile_sha256"):
        out.append(f"{label}: lockfile changed")
    mv = _as_obj(m.get("versions"))
    cv = _as_obj(c.get("versions"))
    for k in sorted(set(mv) | set(cv)):
        old = mv.get(k, _MISSING)
        new = cv.get(k, _MISSING)
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                o = old.get(name, _MISSING)
                n = new.get(name, _MISSING)
                if o == n:
                    continue
                if o is _MISSING:
                    out.append(f"{label}: {name} added ({_fmt(n)})")
                elif n is _MISSING:
                    out.append(f"{label}: {name} removed ({_fmt(o)})")
                else:
                    out.append(f"{label}: {name} {_fmt(o)} -> {_fmt(n)}")
        elif isinstance(old, str) and isinstance(new, str):
            out.append(f"{label}: {k} {old} -> {new}")
        else:
            out.append(f"{label}: {k} changed")
    return out


def _env_changes(m_assets, assets, m_drivers, drivers):
    lines = []
    for m, c in zip(m_assets, assets):
        label = c["kind"] if c["path"] == "." else c["path"]
        lines.extend(_entry_changes(label, m, c))
    for m, c in zip(m_drivers, drivers):
        lines.extend(_entry_changes(c["name"], m, c))
    return lines


def _environment_check(component_id, manifest, repo_root):
    ok, failure, assets, drivers = _current_environment(component_id, repo_root)
    if not ok:
        return failure, []
    m_assets = _as_list(manifest.get("assets"))
    m_drivers = _as_list(manifest.get("drivers"))
    if m_assets == assets and m_drivers == drivers:
        return None, []
    if _env_similar(m_assets, assets) and _env_similar(m_drivers, drivers):
        return "environment differs", _env_changes(m_assets, assets, m_drivers, drivers)
    if m_assets != assets:
        return "assets differ", []
    return "drivers differ", []


# ---------------------------------------------------------------- git

def _spec_inputs_unchanged(slug, repo_root):
    rel = f"gen/{slug}/.provenance.json"

    def git(*args):
        return subprocess.run(["git", *args], cwd=repo_root,
                              capture_output=True, text=True)

    try:
        if git("ls-files", "--error-unmatch", "--", rel).returncode != 0:
            return False
        if git("diff", "--quiet", "HEAD", "--", rel).returncode != 0:
            return False
        log = git("log", "-1", "--format=%H", "--", rel)
        if log.returncode != 0:
            return False
        commit = log.stdout.strip()
        paths = [f"specs/components/{slug}/", "specs/architecture/",
                 "specs/asset-kinds/", "specs/glossary.md"]
        depends = _field(_frontmatter(slug, repo_root) or [], "depends_on") or ""
        for item in depends.lstrip("[").rstrip("]").split(","):
            if item.strip():
                paths.append(f"specs/components/{_slug(item.strip())}/interface/")
        return git("diff", "--quiet", commit, "--", *paths).returncode == 0
    except OSError:
        return False


# ---------------------------------------------------------------- library

def _miss(reason, changes=None):
    return ProvenanceCheckResult(
        hit=False, reason=reason, verification_report=None,
        license_scan=None, secret_scan=None,
        environment_changes=changes or [])


def _trust_judge():
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,
                     spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    path = repo_root / "gen" / slug / ".provenance.json"
    if not path.is_file():
        return _miss("no manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))

    m_gates = manifest.get("gate_versions") or {}
    differing = {k for k in set(m_gates) | set(gate_versions)
                 if m_gates.get(k) != gate_versions.get(k)}
    soft = "generator" not in differing

    cache = []

    def env():
        if not cache:
            cache.append(_environment_check(component_id, manifest, repo_root))
        return cache[0]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        m_parts = manifest.get("spec_bundle_parts")
        parts_test = (spec_bundle_parts is not None and isinstance(m_parts, dict)
                      and m_parts.get("spec") == spec_bundle_parts.get("spec")
                      and m_parts.get("dependency_code")
                      != spec_bundle_parts.get("dependency_code"))
        if soft and parts_test and env()[0] is None:
            return _miss("dependency code differs")
        if (soft and _spec_inputs_unchanged(slug, repo_root)
                and env()[0] in (None, "environment differs")):
            return _miss("hash formula differs")
        return _miss("spec_bundle_hash differs")

    if differing:
        return _miss("gates differ" if soft else "gate_versions differ")

    reason, changes = env()
    if reason is not None:
        return _miss(reason, changes)

    report = manifest.get("verification_report")
    criteria = (report or {}).get("criteria") or []
    if any(c.get("kind") == "llm-judge" for c in criteria) and not _trust_judge():
        return _miss("llm-judge results not trusted")

    return ProvenanceCheckResult(
        hit=True, reason=None, verification_report=report,
        license_scan=manifest.get("license_scan"),
        secret_scan=manifest.get("secret_scan"),
        environment_changes=[])


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load_gen("spec-bundle-assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts"))
    compiler = _load("criterion-compiler", "pipeline/criterion-compiler", repo_root)
    compiler_version = _get(compiler, "GATE_VERSION")
    test_version = _get(_load_gen("test-author", repo_root), "GATE_VERSION")
    verifier_version = _get(_load_gen("verifier-orchestrator", repo_root), "GATE_VERSION")
    license_version = _load_gen("license-scanner", repo_root).gate_version(repo_root)
    secret_version = _load_gen("secret-scanner", repo_root).gate_version(repo_root)
    generator = _load_gen("generator", repo_root)
    generator_version = (f"{_get(generator, 'GATE_VERSION')}+"
                         f"{_get(generator, 'PROMPT_VERSION')}")
    _, _, assets, drivers = _current_environment(component_id, repo_root)
    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions={
            "compiler": compiler_version,
            "generated_test": test_version,
            "verifier": verifier_version,
            "license_scanner": license_version,
            "secret_scanner": secret_version,
            "generator": generator_version,
        },
        assets=assets,
        drivers=drivers,
    )


def _source_hash(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for filename in filenames:
            if filename == ".sealed-provenance.json":
                continue
            full = Path(dirpath) / filename
            files.append((full.relative_to(root).as_posix(), full))
    digest = hashlib.sha256()
    for rel, full in sorted(files):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(full.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    lines = _frontmatter(_slug(component_id), repo_root)
    if not _is_sealed(lines):
        return None
    owners_text = _field(lines, "owners")
    if (owners_text is None or not owners_text.startswith("[")
            or not owners_text.endswith("]")):
        raise ValueError("owners: missing or not a one-line list")
    owners = [o.strip() for o in owners_text[1:-1].split(",")]
    if not _valid_owners(owners):
        raise ValueError("owners: invalid")
    source_path = _field(lines, "source_path")
    if source_path is None or not _valid_source_path(source_path):
        raise ValueError("source_path: missing or invalid")
    source_hash = _source_hash(repo_root / source_path)
    verifier = _load_gen("verifier-orchestrator", repo_root)
    return SealedKey(owners=owners, source_path=source_path,
                     source_hash=source_hash,
                     verifier_version=_get(verifier, "GATE_VERSION"))


def _valid_sealed(doc):
    if not isinstance(doc, dict) or set(doc) != _SEALED_KEYS:
        return False
    ch = doc["characterization"]
    if not isinstance(ch, dict) or set(ch) != _CHAR_KEYS:
        return False
    passed = ch["criteria_passed"]
    total = ch["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        return False
    if ch["overall"] == "pass":
        counts_ok = total >= 1 and passed == total
    else:
        counts_ok = ch["overall"] == "fail"
    return (counts_ok
            and doc["kind"] == "sealed-provenance"
            and _is_int(doc["version"]) and doc["version"] == 1
            and _match(doc["component_id"], "comp-" + _COMPONENT_RE)
            and _valid_owners(doc["owners"])
            and _valid_source_path(doc["source_path"])
            and _match(doc["source_hash"], _SOURCE_HASH_RE)
            and _match(doc["verifier_version"], _VERIFIER_RE)
            and _match(doc["written_at"], _WRITTEN_AT_RE))


def _sealed_result(reason, doc=None):
    hit = reason is None
    return {
        "hit": hit,
        "sealed": reason != "not_sealed",
        "reason": reason,
        "verification_report": {"overall": doc["characterization"]["overall"]} if hit else None,
        "license_scan": None,
        "secret_scan": None,
        "owners": doc["owners"] if hit else None,
        "source_hash": doc["source_hash"] if hit else None,
        "written_at": doc["written_at"] if hit else None,
    }


def check_sealed_provenance(component_id, repo_root):
    repo_root = Path(repo_root)
    key = current_sealed_key(component_id, repo_root)
    if key is None:
        return _sealed_result("not_sealed")
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_result("manifest_missing")
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_result("manifest_invalid")
    if not _valid_sealed(doc):
        return _sealed_result("manifest_invalid")
    if (doc["component_id"] != "comp-" + _slug(component_id)
            or doc["source_path"] != key.source_path):
        return _sealed_result("component_mismatch")
    if doc["source_hash"] != key.source_hash:
        return _sealed_result("source_changed")
    if doc["owners"] != key.owners:
        return _sealed_result("owners_changed")
    if doc["verifier_version"] != key.verifier_version:
        return _sealed_result("verifier_changed")
    if doc["characterization"]["overall"] != "pass":
        return _sealed_result("characterization_failed")
    return _sealed_result(None, doc)


# ---------------------------------------------------------------- CLI

def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        return _usage_error("missing subcommand")
    if argv[0] != "check":
        return _usage_error(f"unknown subcommand: {argv[0]}")
    args = argv[1:]
    positional = []
    values = {}
    i = 0
    while i < len(args):
        token = args[i]
        if token.startswith("-"):
            name, eq, value = token.partition("=")
            if name not in _FLAGS:
                return _usage_error(f"unknown argument: {token}")
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} requires a value")
                i += 1
                value = args[i]
            values[name] = value
        else:
            positional.append(token)
        i += 1

    if len(positional) > 1:
        return _usage_error(f"unknown argument: {positional[1]}")
    if not positional:
        return _usage_error("missing <component-id>")
    component_id = positional[0]
    if re.fullmatch("(comp-)?" + _COMPONENT_RE, component_id) is None:
        return _usage_error(f"invalid component id: {component_id}")
    if "--spec-bundle-hash" not in values:
        return _usage_error("missing --spec-bundle-hash")
    spec_bundle_hash = values["--spec-bundle-hash"]
    if re.fullmatch(_HASH_RE, spec_bundle_hash) is None:
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    if "--gate-versions" not in values:
        return _usage_error("missing --gate-versions")
    try:
        gate_versions = json.loads(values["--gate-versions"])
    except ValueError:
        return _usage_error("--gate-versions is not valid JSON")
    if not isinstance(gate_versions, dict) or not all(
            isinstance(v, str) for v in gate_versions.values()):
        return _usage_error("--gate-versions must be a JSON object of strings")
    output_format = values.get("--format", "text")
    if output_format not in ("json", "text"):
        return _usage_error(f"invalid --format: {output_format}")
    repo_root = Path(values["--repo-root"]) if "--repo-root" in values else Path.cwd()

    result = check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root)
    if output_format == "json":
        print(json.dumps(dict(result)))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
