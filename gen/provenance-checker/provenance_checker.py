"""Provenance checker: decides whether a committed provenance manifest proves
a component was already verified against the current spec state."""

from __future__ import annotations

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

_MISSING = object()

_SLUG_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_COMPONENT_ID_RE = r"comp-[a-z0-9]+(-[a-z0-9]+)*"
_OWNER_RE = r"[a-z0-9]+(-[a-z0-9]+)*"
_SOURCE_PATH_RE = r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?"
_SOURCE_HASH_RE = r"sha256:[0-9a-f]{64}"
_VERIFIER_RE = r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+"
_WRITTEN_AT_RE = r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"
_BUNDLE_HASH_RE = r"sha256:[0-9a-f]+"

_SEALED_KEYS = {
    "kind", "version", "component_id", "owners", "source_path",
    "source_hash", "verifier_version", "characterization", "written_at",
}
_CHARACTERIZATION_KEYS = {"overall", "criteria_passed", "criteria_total"}
_ENV_ONLY_KEYS = {"versions", "lockfile_sha256", "adapter_sha256"}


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

def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _slug(component_id: str) -> str:
    return component_id.removeprefix("comp-")


def _match(pattern: str, value) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _tool_root() -> Path:
    here = Path(__file__).resolve().parent
    for directory in [here, *here.parents]:
        if directory.name == "gen":
            return directory.parent


def _load(repo_root: Path, rel_dir: str, module: str):
    base = Path(repo_root) / rel_dir
    if not base.is_dir():
        base = _tool_root() / rel_dir
    path = base / f"{module}.py"
    search = None
    if not path.is_file():
        path = base / module / "__init__.py"
        search = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module, path, submodule_search_locations=search
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module] = mod
    spec.loader.exec_module(mod)
    return mod


def _frontmatter(repo_root: Path, slug: str) -> list:
    path = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return []
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip() == "---":
            break
        lines.append(line)
    return lines


def _field(lines: list, key: str):
    for line in lines:
        if line.startswith(key + ":"):
            return line[len(key) + 1:].strip()
    return None


def _is_sealed(lines: list) -> bool:
    return any(line.strip() == "sealed: true" for line in lines)


def _current_environment(component_id: str, repo_root: Path):
    """Return (ok, failure_message, assets, drivers) per R-PROVCHECK-009."""
    if _is_sealed(_frontmatter(repo_root, _slug(component_id))):
        return True, None, [], []
    run_environment = _load(repo_root, "gen/run-environment", "run_environment")
    env = _get(run_environment, "prepare")(component_id, Path(repo_root))
    _get(env, "close")()
    return (
        _get(env, "ok"),
        _get(env, "failure_message"),
        list(_get(env, "assets")),
        list(_get(env, "drivers")),
    )


def _git(repo_root: Path, *args):
    try:
        proc = subprocess.run(
            ["git", *args], cwd=str(repo_root), capture_output=True, text=True
        )
    except OSError:
        return 1, ""
    return proc.returncode, proc.stdout


def _spec_inputs_unchanged(slug: str, repo_root: Path) -> bool:
    rel = f"gen/{slug}/.provenance.json"
    if _git(repo_root, "ls-files", "--error-unmatch", "--", rel)[0] != 0:
        return False
    if _git(repo_root, "diff", "--quiet", "HEAD", "--", rel)[0] != 0:
        return False
    code, out = _git(repo_root, "log", "-1", "--format=%H", "--", rel)
    if code != 0:
        return False
    value = _field(_frontmatter(repo_root, slug), "depends_on") or ""
    deps = [_slug(s.strip()) for s in value.strip("[]").split(",") if s.strip()]
    paths = [
        f"specs/components/{slug}/",
        "specs/architecture/",
        "specs/asset-kinds/",
        "specs/glossary.md",
    ] + [f"specs/components/{dep}/interface/" for dep in deps]
    return _git(repo_root, "diff", "--quiet", out.strip(), "--", *paths)[0] == 0


def _parts_test(manifest: dict, spec_bundle_parts) -> bool:
    if spec_bundle_parts is None:
        return False
    parts = manifest.get("spec_bundle_parts")
    return (
        isinstance(parts, dict)
        and parts.get("spec") == spec_bundle_parts.get("spec")
        and parts.get("dependency_code") != spec_bundle_parts.get("dependency_code")
    )


def _env_only(manifest_list: list, current_list: list) -> bool:
    if len(manifest_list) != len(current_list):
        return False
    for m, c in zip(manifest_list, current_list):
        if not isinstance(m, dict) or set(m) != set(c):
            return False
        for key in c:
            if key not in _ENV_ONLY_KEYS and m[key] != c[key]:
                return False
    return True


def _fmt(value) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def _entry_changes(label: str, m: dict, c: dict) -> list:
    lines = []
    if m.get("adapter_sha256") != c.get("adapter_sha256"):
        lines.append(f"{label}: adapter changed")
    if m.get("lockfile_sha256") != c.get("lockfile_sha256"):
        lines.append(f"{label}: lockfile changed")
    mv = m.get("versions")
    mv = mv if isinstance(mv, dict) else {}
    cv = c.get("versions")
    cv = cv if isinstance(cv, dict) else {}
    for key in sorted(set(mv) | set(cv)):
        old = mv.get(key, _MISSING)
        new = cv.get(key, _MISSING)
        if old == new:
            continue
        if isinstance(old, dict) and isinstance(new, dict):
            for name in sorted(set(old) | set(new)):
                o = old.get(name, _MISSING)
                n = new.get(name, _MISSING)
                if o == n:
                    continue
                if o is _MISSING:
                    lines.append(f"{label}: {name} added ({_fmt(n)})")
                elif n is _MISSING:
                    lines.append(f"{label}: {name} removed ({_fmt(o)})")
                else:
                    lines.append(f"{label}: {name} {_fmt(o)} -> {_fmt(n)}")
        elif isinstance(old, str) and isinstance(new, str):
            lines.append(f"{label}: {key} {old} -> {new}")
        else:
            lines.append(f"{label}: {key} changed")
    return lines


def _environment_changes(m_assets, c_assets, m_drivers, c_drivers) -> list:
    lines = []
    for m, c in zip(m_assets, c_assets):
        label = c.get("kind") if c.get("path") == "." else c.get("path")
        lines.extend(_entry_changes(label, m, c))
    for m, c in zip(m_drivers, c_drivers):
        lines.extend(_entry_changes(c.get("name"), m, c))
    return lines


def _compare_environment(component_id: str, repo_root: Path, manifest: dict):
    """Return (reason, environment_changes); reason None when they match."""
    ok, message, assets, drivers = _current_environment(component_id, repo_root)
    if not ok:
        return message, []
    m_assets = manifest.get("assets") or []
    m_drivers = manifest.get("drivers") or []
    if m_assets == assets and m_drivers == drivers:
        return None, []
    if _env_only(m_assets, assets) and _env_only(m_drivers, drivers):
        return "environment differs", _environment_changes(
            m_assets, assets, m_drivers, drivers
        )
    if m_assets != assets:
        return "assets differ", []
    return "drivers differ", []


def _result(hit, reason, report=None, license_scan=None, secret_scan=None,
            changes=None) -> ProvenanceCheckResult:
    return ProvenanceCheckResult(
        hit=hit,
        reason=reason,
        verification_report=report,
        license_scan=license_scan,
        secret_scan=secret_scan,
        environment_changes=list(changes or []),
    )


def _trust_judge() -> bool:
    value = os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "")
    return value.strip().lower() != "false"


# ---------------------------------------------------------------- library

def check_provenance(component_id: str, spec_bundle_hash: str, gate_versions: dict,
                     repo_root: Path, spec_bundle_parts: dict | None = None
                     ) -> ProvenanceCheckResult:
    root = Path(repo_root)
    slug = _slug(component_id)
    path = root / "gen" / slug / ".provenance.json"
    if not path.exists():
        return _result(False, "no manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))

    m_gates = manifest.get("gate_versions") or {}
    differing = [
        key for key in sorted(set(m_gates) | set(gate_versions))
        if m_gates.get(key, _MISSING) != gate_versions.get(key, _MISSING)
    ]
    relaxed = "generator" not in differing

    env_state = []

    def env():
        if not env_state:
            env_state.append(_compare_environment(component_id, root, manifest))
        return env_state[0]

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        if relaxed:
            if _parts_test(manifest, spec_bundle_parts) and env()[0] is None:
                return _result(False, "dependency code differs")
            if (_spec_inputs_unchanged(slug, root)
                    and env()[0] in (None, "environment differs")):
                return _result(False, "hash formula differs")
        return _result(False, "spec_bundle_hash differs")

    if differing:
        return _result(False, "gates differ" if relaxed else "gate_versions differ")

    reason, changes = env()
    if reason is not None:
        return _result(False, reason, changes=changes)

    report = manifest.get("verification_report")
    criteria = (report or {}).get("criteria") or []
    has_judge = any(c.get("kind") == "llm-judge" for c in criteria)
    if has_judge and not _trust_judge():
        return _result(False, "llm-judge results not trusted")

    return _result(
        True, None, report, manifest.get("license_scan"), manifest.get("secret_scan")
    )


def current_provenance_key(component_id: str, repo_root: Path) -> ProvenanceKey:
    root = Path(repo_root)
    assembler = _load(root, "gen/spec-bundle-assembler", "spec_bundle_assembler")
    bundle = _get(assembler, "assemble")(component_id, repo_root=root, mode="cold")
    bundle_hash = _get(bundle, "spec_bundle_hash")
    bundle_parts = dict(_get(bundle, "spec_bundle_parts"))

    compiler = _load(root, "pipeline/criterion-compiler", "criterion_compiler")
    compiler_version = _get(compiler, "GATE_VERSION")
    test_author = _load(root, "gen/test-author", "test_author")
    test_version = _get(test_author, "GATE_VERSION")
    verifier = _load(root, "gen/verifier-orchestrator", "verifier_orchestrator")
    verifier_version = _get(verifier, "GATE_VERSION")
    license_scanner = _load(root, "gen/license-scanner", "license_scanner")
    license_version = _get(license_scanner, "gate_version")(root)
    secret_scanner = _load(root, "gen/secret-scanner", "secret_scanner")
    secret_version = _get(secret_scanner, "gate_version")(root)
    generator = _load(root, "gen/generator", "generator")
    generator_version = (
        f"{_get(generator, 'GATE_VERSION')}+{_get(generator, 'PROMPT_VERSION')}"
    )

    _, _, assets, drivers = _current_environment(component_id, root)

    return ProvenanceKey(
        spec_bundle_hash=bundle_hash,
        spec_bundle_parts=bundle_parts,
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


def _source_hash(base: Path) -> str:
    files = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name == ".sealed-provenance.json":
                continue
            full = Path(dirpath) / name
            files.append((full.relative_to(base).as_posix(), full))
    digest = hashlib.sha256()
    for rel, full in sorted(files, key=lambda item: item[0]):
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(full.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id: str, repo_root: Path) -> SealedKey | None:
    root = Path(repo_root)
    lines = _frontmatter(root, _slug(component_id))
    if not _is_sealed(lines):
        return None

    owners_value = _field(lines, "owners")
    if owners_value is None or not (
        owners_value.startswith("[") and owners_value.endswith("]")
    ):
        raise ValueError("sealed component.md needs owners: [a, b]")
    owners = [item.strip() for item in owners_value[1:-1].split(",")]
    if not all(_match(_OWNER_RE, owner) for owner in owners):
        raise ValueError(f"invalid owners: {owners_value}")

    source_path = _field(lines, "source_path")
    if source_path is None or not _valid_source_path(source_path):
        raise ValueError(f"invalid source_path: {source_path}")

    verifier = _load(root, "gen/verifier-orchestrator", "verifier_orchestrator")
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=_source_hash(root / source_path),
        verifier_version=_get(verifier, "GATE_VERSION"),
    )


def _valid_source_path(value) -> bool:
    return _match(_SOURCE_PATH_RE, value) and value.split("/")[0] != "gen"


def _is_int(value) -> bool:
    return type(value) is int


def _valid_sealed_manifest(data) -> bool:
    if not isinstance(data, dict) or set(data) != _SEALED_KEYS:
        return False
    if data["kind"] != "sealed-provenance":
        return False
    if not (_is_int(data["version"]) and data["version"] == 1):
        return False
    if not _match(_COMPONENT_ID_RE, data["component_id"]):
        return False
    owners = data["owners"]
    if not (isinstance(owners, list) and owners
            and all(_match(_OWNER_RE, owner) for owner in owners)):
        return False
    if not _valid_source_path(data["source_path"]):
        return False
    if not _match(_SOURCE_HASH_RE, data["source_hash"]):
        return False
    if not _match(_VERIFIER_RE, data["verifier_version"]):
        return False
    char = data["characterization"]
    if not isinstance(char, dict) or set(char) != _CHARACTERIZATION_KEYS:
        return False
    if char["overall"] not in ("pass", "fail"):
        return False
    passed, total = char["criteria_passed"], char["criteria_total"]
    if not (_is_int(passed) and _is_int(total) and 0 <= passed <= total):
        return False
    if char["overall"] == "pass" and not (total >= 1 and passed == total):
        return False
    return _match(_WRITTEN_AT_RE, data["written_at"])


def _sealed_result(sealed: bool, reason, manifest=None) -> dict:
    hit = reason is None
    return {
        "hit": hit,
        "sealed": sealed,
        "reason": reason,
        "verification_report": (
            {"overall": manifest["characterization"]["overall"]} if hit else None
        ),
        "license_scan": None,
        "secret_scan": None,
        "owners": manifest["owners"] if hit else None,
        "source_hash": manifest["source_hash"] if hit else None,
        "written_at": manifest["written_at"] if hit else None,
    }


def check_sealed_provenance(component_id: str, repo_root: Path) -> dict:
    root = Path(repo_root)
    key = current_sealed_key(component_id, root)
    if key is None:
        return _sealed_result(False, "not_sealed")
    path = root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_result(True, "manifest_missing")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_result(True, "manifest_invalid")
    if not _valid_sealed_manifest(data):
        return _sealed_result(True, "manifest_invalid")
    if (data["component_id"] != "comp-" + _slug(component_id)
            or data["source_path"] != key.source_path):
        return _sealed_result(True, "component_mismatch")
    if data["source_hash"] != key.source_hash:
        return _sealed_result(True, "source_changed")
    if data["owners"] != key.owners:
        return _sealed_result(True, "owners_changed")
    if data["verifier_version"] != key.verifier_version:
        return _sealed_result(True, "verifier_changed")
    if data["characterization"]["overall"] != "pass":
        return _sealed_result(True, "characterization_failed")
    return _sealed_result(True, None, data)


# ---------------------------------------------------------------- CLI

def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        return _usage_error("missing subcommand")
    if args[0] != "check":
        return _usage_error(f"unknown subcommand: {args[0]}")

    flags = {"--spec-bundle-hash", "--gate-versions", "--repo-root", "--format"}
    values = {}
    positionals = []
    i = 1
    while i < len(args):
        token = args[i]
        if token.startswith("--"):
            name, eq, value = token.partition("=")
            if name not in flags:
                return _usage_error(f"unknown argument: {token}")
            if not eq:
                if i + 1 >= len(args):
                    return _usage_error(f"{name} requires a value")
                i += 1
                value = args[i]
            values[name] = value
        else:
            positionals.append(token)
        i += 1

    if len(positionals) > 1:
        return _usage_error(f"unknown argument: {positionals[1]}")
    if not positionals:
        return _usage_error("missing <component-id>")
    component_id = positionals[0]
    if not _match(_SLUG_RE, component_id):
        return _usage_error(f"invalid component id: {component_id}")

    if "--spec-bundle-hash" not in values:
        return _usage_error("missing --spec-bundle-hash")
    spec_bundle_hash = values["--spec-bundle-hash"]
    if not _match(_BUNDLE_HASH_RE, spec_bundle_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")

    if "--gate-versions" not in values:
        return _usage_error("missing --gate-versions")
    try:
        gate_versions = json.loads(values["--gate-versions"])
    except ValueError:
        return _usage_error("--gate-versions is not valid JSON")
    if not (isinstance(gate_versions, dict) and all(
            isinstance(k, str) and isinstance(v, str)
            for k, v in gate_versions.items())):
        return _usage_error("--gate-versions must be a JSON object of strings")

    fmt = values.get("--format", "text")
    if fmt not in ("json", "text"):
        return _usage_error(f"invalid --format: {fmt}")

    repo_root = Path(values.get("--repo-root", "."))
    result = check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root)
    if fmt == "json":
        print(json.dumps(dict(result)))
    else:
        print(f"{'hit' if result['hit'] else 'miss'} {component_id}")
    return 0
