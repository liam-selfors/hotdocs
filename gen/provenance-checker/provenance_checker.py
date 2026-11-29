"""Provenance checker: decides whether a committed provenance manifest proves
a component was already verified against the exact current spec state."""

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

__all__ = [
    "ProvenanceCheckResult",
    "ProvenanceKey",
    "SealedKey",
    "check_provenance",
    "current_provenance_key",
    "current_sealed_key",
    "check_sealed_provenance",
    "main",
]

USAGE = (
    "usage: hotdocs provenance check <component-id> --spec-bundle-hash=<h> "
    "--gate-versions=<json> [--repo-root=<dir>] [--format=json|text]"
)

_FLAGS = ("--spec-bundle-hash", "--gate-versions", "--repo-root", "--format")
_COMPONENT_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_HASH = re.compile(r"sha256:[0-9a-f]+")

_ENV_ONLY_KEYS = ("versions", "lockfile_sha256", "adapter_sha256")

_SEALED_KEYS = {
    "kind",
    "version",
    "component_id",
    "owners",
    "source_path",
    "source_hash",
    "verifier_version",
    "characterization",
    "written_at",
}
_CHARACTERIZATION_KEYS = {"overall", "criteria_passed", "criteria_total"}
_SEALED_COMPONENT_ID = re.compile(r"comp-[a-z0-9]+(-[a-z0-9]+)*")
_OWNER = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_SOURCE_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*/?")
_SOURCE_HASH = re.compile(r"sha256:[0-9a-f]{64}")
_VERIFIER_VERSION = re.compile(r"verifier-orchestrator@[0-9]+\.[0-9]+\.[0-9]+")
_WRITTEN_AT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


# --------------------------------------------------------------------------
# Result types
# --------------------------------------------------------------------------


@dataclass
class ProvenanceCheckResult:
    hit: bool
    reason: object
    verification_report: object
    license_scan: object
    secret_scan: object

    def to_dict(self) -> dict:
        return {
            "hit": self.hit,
            "reason": self.reason,
            "verification_report": self.verification_report,
            "license_scan": self.license_scan,
            "secret_scan": self.secret_scan,
        }

    def __getitem__(self, key):
        return self.to_dict()[key]

    def get(self, key, default=None):
        return self.to_dict().get(key, default)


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


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _get(obj, name):
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _slug(component_id: str) -> str:
    return component_id.removeprefix("comp-")


def _tool_root() -> Path:
    return next(p.parent for p in Path(__file__).resolve().parents if p.name == "gen")


def _load_dependency(slug: str, repo_root: Path):
    module_name = slug.replace("-", "_")
    if slug == "criterion-compiler":
        relative = Path("pipeline", "criterion-compiler")
    else:
        relative = Path("gen", slug)
    directory = Path(repo_root) / relative
    if not directory.is_dir():
        directory = _tool_root() / relative
    path = directory / f"{module_name}.py"
    search = None
    if not path.is_file():
        path = directory / module_name / "__init__.py"
        search = [str(path.parent)]
    spec = importlib.util.spec_from_file_location(
        module_name, path, submodule_search_locations=search
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


def _frontmatter(repo_root: Path, slug: str):
    path = Path(repo_root) / "specs" / "components" / slug / "component.md"
    if not path.is_file():
        return None
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip() == "---":
            break
        lines.append(line.strip())
    return lines


def _field(lines, key):
    return next(
        (line.split(":", 1)[1].strip() for line in lines if line.startswith(key + ":")),
        None,
    )


def _is_sealed(repo_root: Path, slug: str) -> bool:
    lines = _frontmatter(repo_root, slug)
    return lines is not None and "sealed: true" in lines


def _current_environment(component_id: str, repo_root: Path):
    if _is_sealed(repo_root, _slug(component_id)):
        return True, None, [], []
    run_environment = _load_dependency("run-environment", repo_root)
    env = run_environment.prepare(component_id, repo_root)
    _get(env, "close")()
    return (
        _get(env, "ok"),
        _get(env, "failure_message"),
        list(_get(env, "assets")),
        list(_get(env, "drivers")),
    )


def _similar(manifest_list, current_list) -> bool:
    return (
        isinstance(manifest_list, list)
        and len(manifest_list) == len(current_list)
        and all(
            isinstance(m, dict)
            and set(m) == set(c)
            and all(m[k] == c[k] for k in c if k not in _ENV_ONLY_KEYS)
            for m, c in zip(manifest_list, current_list)
        )
    )


def _environment_reason(component_id: str, repo_root: Path, manifest: dict):
    ok, failure_message, assets, drivers = _current_environment(component_id, repo_root)
    if not ok:
        return failure_message
    manifest_assets = manifest.get("assets")
    manifest_drivers = manifest.get("drivers") or []
    if manifest_assets is None:
        return "assets differ"
    similar = _similar(manifest_assets, assets) and _similar(manifest_drivers, drivers)
    if manifest_assets != assets:
        return "environment differs" if similar else "assets differ"
    if manifest_drivers != drivers:
        return "environment differs" if similar else "drivers differ"
    return None


def _spec_inputs_unchanged(slug: str, repo_root: Path) -> bool:
    manifest_rel = f"gen/{slug}/.provenance.json"

    def git(*args):
        return subprocess.run(
            ["git", *args], cwd=repo_root, capture_output=True, text=True
        )

    lines = _frontmatter(repo_root, slug) or []
    depends = _field(lines, "depends_on") or ""
    inner = depends[depends.find("[") + 1 : depends.find("]")]
    dep_slugs = [_slug(item.strip()) for item in inner.split(",") if item.strip()]
    paths = [
        f"specs/components/{slug}/",
        "specs/architecture/",
        "specs/asset-kinds/",
        "specs/glossary.md",
    ] + [f"specs/components/{dep}/interface/" for dep in dep_slugs]
    try:
        if git("ls-files", "--error-unmatch", "--", manifest_rel).returncode != 0:
            return False
        status = git("status", "--porcelain", "--", manifest_rel)
        if status.returncode != 0 or status.stdout.strip():
            return False
        log = git("log", "-1", "--format=%H", "--", manifest_rel)
        commit = log.stdout.strip()
        if log.returncode != 0 or not commit:
            return False
        return git("diff", "--quiet", commit, "--", *paths).returncode == 0
    except OSError:
        return False


def _trust_judge() -> bool:
    return os.environ.get("VAR_TRUST_JUDGE_PROVENANCE", "").strip().lower() != "false"


def _miss(reason: str) -> ProvenanceCheckResult:
    return ProvenanceCheckResult(False, reason, None, None, None)


# --------------------------------------------------------------------------
# check_provenance
# --------------------------------------------------------------------------


def _hash_miss_reason(component_id, slug, repo_root, manifest, gates_allowed, spec_bundle_parts):
    if not gates_allowed:
        return "spec_bundle_hash differs"
    manifest_parts = manifest.get("spec_bundle_parts")
    parts_test = (
        spec_bundle_parts is not None
        and isinstance(manifest_parts, dict)
        and manifest_parts.get("spec") == spec_bundle_parts.get("spec")
        and manifest_parts.get("dependency_code") != spec_bundle_parts.get("dependency_code")
    )
    formula_test = _spec_inputs_unchanged(slug, repo_root)
    if not (parts_test or formula_test):
        return "spec_bundle_hash differs"
    env_reason = _environment_reason(component_id, repo_root, manifest)
    if parts_test and env_reason is None:
        return "dependency code differs"
    if formula_test and env_reason in (None, "environment differs"):
        return "hash formula differs"
    return "spec_bundle_hash differs"


def check_provenance(
    component_id: str,
    spec_bundle_hash: str,
    gate_versions: dict,
    repo_root: Path,
    spec_bundle_parts: dict | None = None,
) -> ProvenanceCheckResult:
    repo_root = Path(repo_root)
    slug = _slug(component_id)
    path = repo_root / "gen" / slug / ".provenance.json"
    if not path.is_file():
        return _miss("no manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))

    manifest_gates = manifest.get("gate_versions") or {}
    differing = {
        key
        for key in set(manifest_gates) | set(gate_versions)
        if manifest_gates.get(key) != gate_versions.get(key)
    }
    gates_allowed = "generator" not in differing

    if manifest.get("spec_bundle_hash") != spec_bundle_hash:
        return _miss(
            _hash_miss_reason(
                component_id, slug, repo_root, manifest, gates_allowed, spec_bundle_parts
            )
        )
    if differing:
        return _miss("gates differ" if gates_allowed else "gate_versions differ")

    env_reason = _environment_reason(component_id, repo_root, manifest)
    if env_reason is not None:
        return _miss(env_reason)

    report = manifest.get("verification_report") or {}
    criteria = report.get("criteria") or []
    if any(c.get("kind") == "llm-judge" for c in criteria) and not _trust_judge():
        return _miss("llm-judge results not trusted")

    return ProvenanceCheckResult(
        True,
        None,
        manifest.get("verification_report"),
        manifest.get("license_scan"),
        manifest.get("secret_scan"),
    )


# --------------------------------------------------------------------------
# current_provenance_key
# --------------------------------------------------------------------------


def current_provenance_key(component_id: str, repo_root: Path) -> ProvenanceKey:
    repo_root = Path(repo_root)
    assembler = _load_dependency("spec-bundle-assembler", repo_root)
    bundle = assembler.assemble(component_id, repo_root=repo_root, mode="cold")
    spec_bundle_hash = _get(bundle, "spec_bundle_hash")
    spec_bundle_parts = dict(_get(bundle, "spec_bundle_parts"))

    compiler = _load_dependency("criterion-compiler", repo_root).GATE_VERSION
    generated_test = _load_dependency("test-author", repo_root).GATE_VERSION
    verifier = _load_dependency("verifier-orchestrator", repo_root).GATE_VERSION
    license_scanner = _load_dependency("license-scanner", repo_root).gate_version(repo_root)
    secret_scanner = _load_dependency("secret-scanner", repo_root).gate_version(repo_root)
    generator = _load_dependency("generator", repo_root)
    generator_version = f"{generator.GATE_VERSION}+{generator.PROMPT_VERSION}"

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


# --------------------------------------------------------------------------
# Sealed components
# --------------------------------------------------------------------------


def _valid_owners(owners) -> bool:
    return (
        isinstance(owners, list)
        and len(owners) > 0
        and all(isinstance(o, str) and _OWNER.fullmatch(o) for o in owners)
    )


def _valid_source_path(source_path) -> bool:
    return (
        isinstance(source_path, str)
        and _SOURCE_PATH.fullmatch(source_path) is not None
        and source_path.split("/")[0] != "gen"
    )


def _matches(pattern, value) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _is_int(value) -> bool:
    return type(value) is int


def _valid_sealed_manifest(data) -> bool:
    if not isinstance(data, dict) or set(data) != _SEALED_KEYS:
        return False
    characterization = data["characterization"]
    if not isinstance(characterization, dict) or set(characterization) != _CHARACTERIZATION_KEYS:
        return False
    overall = characterization["overall"]
    passed = characterization["criteria_passed"]
    total = characterization["criteria_total"]
    if overall not in ("pass", "fail") or not _is_int(passed) or not _is_int(total):
        return False
    if not 0 <= passed <= total:
        return False
    if overall == "pass" and (total < 1 or passed != total):
        return False
    return (
        data["kind"] == "sealed-provenance"
        and _is_int(data["version"])
        and data["version"] == 1
        and _matches(_SEALED_COMPONENT_ID, data["component_id"])
        and _valid_owners(data["owners"])
        and _valid_source_path(data["source_path"])
        and _matches(_SOURCE_HASH, data["source_hash"])
        and _matches(_VERIFIER_VERSION, data["verifier_version"])
        and _matches(_WRITTEN_AT, data["written_at"])
    )


def _source_hash(base: Path) -> str:
    entries = sorted(
        (path.relative_to(base).as_posix(), path)
        for path in base.rglob("*")
        if path.is_file()
        and path.name != ".sealed-provenance.json"
        and "__pycache__" not in path.relative_to(base).parts[:-1]
    )
    digest = hashlib.sha256()
    for relative, path in entries:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(component_id: str, repo_root: Path) -> SealedKey | None:
    repo_root = Path(repo_root)
    lines = _frontmatter(repo_root, _slug(component_id))
    if lines is None or "sealed: true" not in lines:
        return None

    owners_value = _field(lines, "owners")
    if owners_value is None or not (owners_value.startswith("[") and owners_value.endswith("]")):
        raise ValueError("component.md: missing or invalid owners")
    owners = [item.strip() for item in owners_value[1:-1].split(",")]
    if not _valid_owners(owners):
        raise ValueError("component.md: missing or invalid owners")

    source_path = _field(lines, "source_path")
    if not _valid_source_path(source_path):
        raise ValueError("component.md: missing or invalid source_path")

    source_hash = _source_hash(repo_root / source_path)
    verifier_version = _load_dependency("verifier-orchestrator", repo_root).GATE_VERSION
    return SealedKey(
        owners=owners,
        source_path=source_path,
        source_hash=source_hash,
        verifier_version=verifier_version,
    )


def _sealed_result(reason, sealed=True, manifest=None) -> dict:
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
    repo_root = Path(repo_root)
    key = current_sealed_key(component_id, repo_root)
    if key is None:
        return _sealed_result("not_sealed", sealed=False)
    path = repo_root / key.source_path / ".sealed-provenance.json"
    if not path.exists():
        return _sealed_result("manifest_missing")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _sealed_result("manifest_invalid")
    if not _valid_sealed_manifest(data):
        return _sealed_result("manifest_invalid")
    if (
        data["component_id"] != "comp-" + _slug(component_id)
        or data["source_path"] != key.source_path
    ):
        return _sealed_result("component_mismatch")
    if data["source_hash"] != key.source_hash:
        return _sealed_result("source_changed")
    if data["owners"] != key.owners:
        return _sealed_result("owners_changed")
    if data["verifier_version"] != key.verifier_version:
        return _sealed_result("verifier_changed")
    if data["characterization"]["overall"] != "pass":
        return _sealed_result("characterization_failed")
    return _sealed_result(None, manifest=data)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _usage_error(cause: str) -> int:
    print(f"usage error: {cause}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 2


def _parse_gate_versions(text: str):
    try:
        value = json.loads(text)
    except ValueError:
        return None
    if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
        return None
    return value


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] != "check":
        return _usage_error("expected subcommand 'check'")
    rest = args[1:]
    flags = {}
    positional = []
    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--"):
            name, sep, value = token.partition("=")
            if name not in _FLAGS:
                return _usage_error(f"unknown argument: {token}")
            if not sep:
                if i + 1 == len(rest):
                    return _usage_error(f"{name} needs a value")
                i += 1
                value = rest[i]
            flags[name] = value
        else:
            positional.append(token)
        i += 1

    if len(positional) > 1:
        return _usage_error(f"unknown argument: {positional[1]}")
    if not positional:
        return _usage_error("missing <component-id>")
    if "--spec-bundle-hash" not in flags:
        return _usage_error("missing --spec-bundle-hash")
    if "--gate-versions" not in flags:
        return _usage_error("missing --gate-versions")

    component_id = positional[0]
    if not _COMPONENT_ID.fullmatch(component_id):
        return _usage_error(f"invalid component id: {component_id}")
    spec_bundle_hash = flags["--spec-bundle-hash"]
    if not _HASH.fullmatch(spec_bundle_hash):
        return _usage_error(f"invalid --spec-bundle-hash: {spec_bundle_hash}")
    gate_versions = _parse_gate_versions(flags["--gate-versions"])
    if gate_versions is None:
        return _usage_error("--gate-versions must be a JSON object of strings to strings")
    output_format = flags.get("--format", "text")
    if output_format not in ("json", "text"):
        return _usage_error(f"invalid --format: {output_format}")

    repo_root = Path(flags.get("--repo-root", "."))
    result = check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root)
    if output_format == "json":
        print(json.dumps(result.to_dict()))
    else:
        print(f"{'hit' if result.hit else 'miss'} {component_id}")
    return 0
