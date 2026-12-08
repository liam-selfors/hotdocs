"""Provenance checker: decides whether a component's committed provenance
manifest proves it was already verified against the current spec state."""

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
_ENV_ONLY_KEYS = ("versions", "lockfile_sha256", "adapter_sha256")

_COMPONENT_ARG_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_HASH_ARG_RE = re.compile(r"sha256:[0-9a-f]+")

_COMPONENT_ID_RE = re.compile(r"comp-[a-z0-9]+(-[a-z0-9]+)*")
_OWNER_RE = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_SOURCE_PATH_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?")
_SOURCE_HASH_RE = re.compile(r"sha256:[0-9a-f]{64}")
_VERIFIER_RE = re.compile(r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+")
_WRITTEN_AT_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")

_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path",
    "source_hash", "verifier_version", "characterization", "written_at",
}
_CHARACTERIZATION_KEYS = {"overall", "criteria_passed", "criteria_total"}


class ProvenanceCheckResult(dict):
    """A ProvenanceCheckResult: a dict whose keys also read as attributes."""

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


def _get(obj, key):
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key)


def _slug(component_id):
    return component_id.removeprefix("comp-")


def _tool_root():
    for parent in Path(__file__).resolve().parents:
        if parent.name == "gen":
            return parent.parent


def _load(rel_dir, module, repo_root):
    directory = Path(repo_root) / rel_dir
    if not directory.is_dir():
        directory = _tool_root() / rel_dir
    module_file = directory / f"{module}.py"
    if module_file.is_file():
        spec = importlib.util.spec_from_file_location(module, module_file)
    else:
        package = directory / module
        spec = importlib.util.spec_from_file_location(
            module, package / "__init__.py",
            submodule_search_locations=[str(package)],
        )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module] = mod
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = previous
    return mod


def _frontmatter(path):
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        out.append(line)
    return out


def _fm_value(lines, key):
    for line in lines:
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return None


def _component_md(slug, repo_root):
    return Path(repo_root) / "specs" / "components" / slug / "component.md"


def _is_sealed(slug, repo_root):
    return _fm_value(_frontmatter(_component_md(slug, repo_root)), "sealed") == "true"


def _dependency_slugs(slug, repo_root):
    value = _fm_value(_frontmatter(_component_md(slug, repo_root)), "depends_on")
    if value is None:
        return []
    return [_slug(item.strip()) for item in value[1:-1].split(",") if item.strip()]


def _environment(component_id, repo_root):
    if _is_sealed(_slug(component_id), repo_root):
        return True, None, [], []
    run_environment = _load("gen/run-environment", "run_environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    _get(env, "close")()
    return (
        bool(_get(env, "ok")),
        _get(env, "failure_message"),
        [dict(entry) for entry in _get(env, "assets")],
        [dict(entry) for entry in _get(env, "drivers")],
    )


def _similar(manifest_list, current_list):
    return len(manifest_list) == len(current_list) and all(
        isinstance(m, dict)
        and set(m) == set(c)
        and all(m[k] == c[k] for k in c if k not in _ENV_ONLY_KEYS)
        for m, c in zip(manifest_list, current_list)
    )


def _env_matches(manifest, env, allow_similar):
    ok, _failure, assets, drivers = env
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    if not ok:
        return False
    if m_assets == assets and m_drivers == drivers:
        return True
    return allow_similar and _similar(m_assets, assets) and _similar(m_drivers, drivers)


def _parts_test(manifest, spec_bundle_parts):
    m_parts = manifest.get("spec_bundle_parts")
    return (
        spec_bundle_parts is not None
        and isinstance(m_parts, dict)
        and m_parts.get("spec") == _get(spec_bundle_parts, "spec")
        and m_parts.get("dependency_code") != _get(spec_bundle_parts, "dependency_code")
    )


def _spec_inputs_unchanged(slug, repo_root):
    rel = f"gen/{slug}/.provenance.json"

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=repo_root, capture_output=True, text=True,
        )

    try:
        if git("ls-files", "--error-unmatch", "--", rel).returncode != 0:
            return False
        if git("diff", "--quiet", "HEAD", "--", rel).returncode != 0:
            return False
        log = git("log", "-1", "--format=%H", "--", rel)
        commit = log.stdout.strip()
        if log.returncode != 0 or not commit:
            return False
        paths = [
            f"specs/components/{slug}/",
            "specs/architecture/",
            "specs/asset-kinds/",
            "specs/glossary.md",
        ] + [f"specs/components/{dep}/interface/" for dep in _dependency_slugs(slug, repo_root)]
        return git("diff", "--quiet", commit, "--", *paths).returncode == 0
    except OSError:
        return False


def _has_judge(report):
    criteria = (report or {}).get("criteria") or []
    return any(c.get("kind") == "llm-judge" for c in criteria)


def _trust_judge():
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def _miss(reason):
    return ProvenanceCheckResult(
        hit=False, reason=reason,
        verification_report=None, license_scan=None, secret_scan=None,
    )


# ---------------------------------------------------------------- library


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root,
                     spec_bundle_parts=None):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    path = repo_root / "gen" / slug / ".provenance.json"
    if not path.is_file():
        return _miss("no manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))

    m_gates = manifest.get("gate_versions") or {}
    differing = {
        k for k in set(m_gates) | set(gate_versions)
        if m_gates.get(k) != gate_versions.get(k)
    }
    producer_ok = "generator" not in differing

    cache = []

    def environment():
        if not cache:
            cache.append(_environment(component_id, repo_root))
        return cache[0]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        reason = "spec_bundle_hash differs"
        if producer_ok:
            if _parts_test(manifest, spec_bundle_parts) and _env_matches(
                    manifest, environment(), False):
                reason = "dependency code differs"
            elif _spec_inputs_unchanged(slug, repo_root) and _env_matches(
                    manifest, environment(), True):
                reason = "hash formula differs"
        return _miss(reason)

    if differing:
        return _miss("gates differ" if producer_ok else "gate_versions differ")

    ok, failure_message, assets, drivers = environment()
    if not ok:
        return _miss(failure_message)
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    similar = _similar(m_assets, assets) and _similar(m_drivers, drivers)
    if m_assets != assets:
        return _miss("environment differs" if similar else "assets differ")
    if m_drivers != drivers:
        return _miss("environment differs" if similar else "drivers differ")

    report = manifest.get("verification_report")
    if _has_judge(report) and not _trust_judge():
        return _miss("llm-judge results not trusted")

    return ProvenanceCheckResult(
        hit=True, reason=None,
        verification_report=report,
        license_scan=manifest.get("license_scan"),
        secret_scan=manifest.get("secret_scan"),
    )


def current_provenance_key(component_id, repo_root):
    repo_root = Path(repo_root)
    assembler = _load("gen/spec-bundle-assembler", "spec_bundle_assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts"))

    compiler = _load("pipeline/criterion-compiler", "criterion_compiler", repo_root).GATE_VERSION
    generated_test = _load("gen/test-author", "test_author", repo_root).GATE_VERSION
    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root).GATE_VERSION
    license_version = _load("gen/license-scanner", "license_scanner", repo_root).gate_version(repo_root)
    secret_version = _load("gen/secret-scanner", "secret_scanner", repo_root).gate_version(repo_root)
    generator = _load("gen/generator", "generator", repo_root)
    generator_version = f"{generator.GATE_VERSION}+{generator.PROMPT_VERSION}"

    _ok, _failure, assets, drivers = _environment(component_id, repo_root)

    return ProvenanceKey(
        spec_bundle_hash=spec_bundle_hash,
        spec_bundle_parts=spec_bundle_parts,
        gate_versions={
            "compiler": compiler,
            "generated_test": generated_test,
            "verifier": verifier,
            "license_scanner": license_version,
            "secret_scanner": secret_version,
            "generator": generator_version,
        },
        assets=assets,
        drivers=drivers,
    )


def _valid_source_path(value):
    return (
        isinstance(value, str)
        and _SOURCE_PATH_RE.fullmatch(value) is not None
        and value.split("/")[0] != "gen"
    )


def _valid_owners(value):
    return (
        isinstance(value, list)
        and len(value) >= 1
        and all(isinstance(o, str) and _OWNER_RE.fullmatch(o) for o in value)
    )


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _is_int(value):
    return type(value) is int


def _valid_sealed_manifest(doc):
    if not isinstance(doc, dict) or set(doc) != _SEALED_KEYS:
        return False
    char = doc["characterization"]
    if not isinstance(char, dict) or set(char) != _CHARACTERIZATION_KEYS:
        return False
    passed = char["criteria_passed"]
    total = char["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        return False
    if char["overall"] == "pass":
        if total < 1 or passed != total:
            return False
    elif char["overall"] != "fail":
        return False
    return (
        doc["kind"] == "sealed-provenance"
        and _is_int(doc["version"]) and doc["version"] == 1
        and _matches(_COMPONENT_ID_RE, doc["component_id"])
        and _valid_owners(doc["owners"])
        and _valid_source_path(doc["source_path"])
        and _matches(_SOURCE_HASH_RE, doc["source_hash"])
        and _matches(_VERIFIER_RE, doc["verifier_version"])
        and _matches(_WRITTEN_AT_RE, doc["written_at"])
    )


def current_sealed_key(component_id, repo_root):
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    lines = _frontmatter(_component_md(slug, repo_root))
    if _fm_value(lines, "sealed") != "true":
        return None

    owners_raw = _fm_value(lines, "owners")
    if owners_raw is None or not (owners_raw.startswith("[") and owners_raw.endswith("]")):
        raise ValueError(f"{component_id}: invalid or missing owners")
    owners = [item.strip() for item in owners_raw[1:-1].split(",")]
    if not _valid_owners(owners):
        raise ValueError(f"{component_id}: invalid or missing owners")

    source_path = _fm_value(lines, "source_path")
    if not _valid_source_path(source_path):
        raise ValueError(f"{component_id}: invalid or missing source_path")

    root = repo_root / source_path
    entries = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name != ".sealed-provenance.json":
                full = Path(dirpath) / name
                entries.append((full.relative_to(root).as_posix(), full))
    digest = hashlib.sha256()
    for rel, full in sorted(entries):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(full.read_bytes())
        digest.update(b"\0")

    verifier = _load("gen/verifier-orchestrator", "verifier_orchestrator", repo_root)
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash="sha256:" + digest.hexdigest(),
        verifier_version=verifier.GATE_VERSION,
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
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_miss("manifest_invalid")
    if not _valid_sealed_manifest(doc):
        return _sealed_miss("manifest_invalid")
    if doc["component_id"] != "comp-" + _slug(component_id) or doc["source_path"] != key.source_path:
        return _sealed_miss("component_mismatch")
    if doc["source_hash"] != key.source_hash:
        return _sealed_miss("source_changed")
    if doc["owners"] != key.owners:
        return _sealed_miss("owners_changed")
    if doc["verifier_version"] != key.verifier_version:
        return _sealed_miss("verifier_changed")
    if doc["characterization"]["overall"] != "pass":
        return _sealed_miss("characterization_failed")
    return {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": doc["characterization"]["overall"]},
        "license_scan": None,
        "secret_scan": None,
        "owners": doc["owners"],
        "source_hash": doc["source_hash"],
        "written_at": doc["written_at"],
    }


# ---------------------------------------------------------------- CLI


def _usage_error(cause):
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    args = list(argv)
    if args[:1] != ["check"]:
        return _usage_error("expected subcommand 'check'")

    flags = {}
    positional = []
    i = 1
    while i < len(args):
        token = args[i]
        if token.startswith("--"):
            name, eq, value = token.partition("=")
            if name not in _FLAGS:
                return _usage_error(f"unknown argument: {token}")
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = args[i]
            flags[name] = value
        else:
            positional.append(token)
        i += 1

    if len(positional) > 1:
        return _usage_error(f"unknown argument: {positional[1]}")
    if not positional:
        return _usage_error("missing <component-id>")
    component_id = positional[0]
    if not _COMPONENT_ARG_RE.fullmatch(component_id):
        return _usage_error(f"invalid component id: {component_id}")
    if "--spec-bundle-hash" not in flags:
        return _usage_error("missing --spec-bundle-hash")
    spec_bundle_hash = flags["--spec-bundle-hash"]
    if not _HASH_ARG_RE.fullmatch(spec_bundle_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    if "--gate-versions" not in flags:
        return _usage_error("missing --gate-versions")
    try:
        gate_versions = json.loads(flags["--gate-versions"])
    except ValueError:
        gate_versions = None
    if not isinstance(gate_versions, dict) or not all(
            isinstance(v, str) for v in gate_versions.values()):
        return _usage_error("--gate-versions must be a JSON object of strings to strings")
    output_format = flags.get("--format", "text")
    if output_format not in ("json", "text"):
        return _usage_error(f"invalid --format: {output_format}")
    repo_root = Path(flags.get("--repo-root", "."))

    result = check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root)
    if output_format == "json":
        print(json.dumps(dict(result)))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
