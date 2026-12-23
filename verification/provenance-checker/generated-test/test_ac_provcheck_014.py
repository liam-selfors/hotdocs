# hotdocs-criterion: sha256:6a53efa62f563987605f89a99dec56dbb84f5ec129a076d73c6b9a6b0505557c
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ADAPTER_STUBS = (
    "def layout_errors(asset_file):\n"
    "    return []\n"
    "def surface(asset_file):\n"
    "    return {'names': []}\n"
    "def asset_runner(asset_file):\n"
    "    def run(entry, args):\n"
    "        return None\n"
    "    return run\n"
    "def strength_sites(asset_file):\n"
    "    return []\n"
    "def apply_site(asset_file, site):\n"
    "    return None\n"
)


def python_adapter_src(log, ok, reason):
    return (
        "KIND = 'python'\n"
        "LOG = " + repr(str(log)) + "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "def provision(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('python\\n')\n"
        "    return {'ok': " + repr(ok) + ", 'reason': " + repr(reason)
        + ", 'versions': {'python': '3.12.4', 'packages': " + repr(PK) + "}"
        + ", 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
        + ADAPTER_STUBS
    )


def fake_adapter_src(log, ok, reason):
    return (
        "KIND = 'fake'\n"
        "LOG = " + repr(str(log)) + "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "def provision(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('fake\\n')\n"
        "    return {'ok': " + repr(ok) + ", 'reason': " + repr(reason)
        + ", 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
        + ADAPTER_STUBS
    )


ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "class SpecBundle:\n"
    "    def __init__(self, component_id):\n"
    "        self.component_id = component_id\n"
    "        self.spec_bundle_hash = 'sha256:abc'\n"
    "        self.spec = ''\n"
    "        self.interface = ''\n"
    "        self.constraints = ''\n"
    "        self.dependency_interfaces = {}\n"
    "        self.dependency_context = {}\n"
    "        self.dependency_usage = {}\n"
    "        self.vars = {}\n"
    "        self.glossary = ''\n"
    "        self.hint_code = None\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}\n"
    "    def __getitem__(self, key):\n"
    "        return getattr(self, key)\n"
    "    def get(self, key, default=None):\n"
    "        return getattr(self, key, default)\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    return SpecBundle(component_id)\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    raise PreconditionFailure('not available in this fixture')\n"
)

WRITER_SRC = (
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    return None\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    return None\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)


def plant_stand_ins(repo):
    write(repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SRC)
    write(repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
          "GATE_VERSION = " + repr("cc@1") + "\n")
    write(repo / "gen" / "test-author" / "test_author.py",
          "GATE_VERSION = " + repr("ta@1") + "\n")
    write(repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
          "GATE_VERSION = " + repr("vo@1") + "\n")
    write(repo / "gen" / "license-scanner" / "license_scanner.py",
          "def gate_version(repo_root):\n    return " + repr("ls@1") + "\n"
          "def scan(component_id, repo_root):\n    raise RuntimeError('scan must not be called')\n")
    write(repo / "gen" / "secret-scanner" / "secret_scanner.py",
          "def gate_version(repo_root):\n    return " + repr("ss@1") + "\n"
          "def scan(repo_root):\n    raise RuntimeError('scan must not be called')\n")
    write(repo / "gen" / "generator" / "generator.py",
          "GATE_VERSION = " + repr("gen@3") + "\nPROMPT_VERSION = " + repr("v11") + "\n")
    write(repo / "gen" / "provenance-writer" / "provenance_writer.py", WRITER_SRC)


def component_md(assets_line, sealed):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
    )
    if assets_line:
        text += assets_line + "\n"
    if sealed:
        text += "sealed: true\nsource_path: legacy/foo/\n"
    text += "---\n\n# Foo\n"
    return text


def build(tmp_path, name, fake_ok=True, fake_reason="", py_ok=True, py_reason="",
          assets_line="assets: [fake:static/a.fake]", sealed=False):
    base = tmp_path / name
    repo = base / "repo"
    side = base / "side"
    side.mkdir(parents=True)
    repo.mkdir(parents=True)
    log = side / "provision.log"

    plant_stand_ins(repo)
    py_path = repo / "gen" / "kind-python" / "kind_python.py"
    write(py_path, python_adapter_src(log, py_ok, py_reason))
    fake_path = repo / "gen" / "kind-fake" / "kind_fake.py"
    write(fake_path, fake_adapter_src(log, fake_ok, fake_reason))
    def_path = repo / "specs" / "architecture" / "asset-kind-fake.md"
    write(def_path, "# Asset kind: fake\n\nA fixed fake definition.\n")
    comp_path = repo / "specs" / "components" / "foo" / "component.md"
    write(comp_path, component_md(assets_line, sealed))
    if sealed:
        write(repo / "legacy" / "foo" / "foo.py", "X = 1\n")

    P = {"kind": "python", "path": ".", "definition_sha256": None,
         "adapter_sha256": sha_of(py_path),
         "versions": {"python": "3.12.4", "packages": PK}, "lockfile_sha256": None}
    F = {"kind": "fake", "path": "static/a.fake", "definition_sha256": sha_of(def_path),
         "adapter_sha256": sha_of(fake_path),
         "versions": {"fakec": "2.0.0"}, "lockfile_sha256": None}
    return {"repo": repo, "log": log, "P": P, "E": [P, F],
            "def_path": def_path, "comp_path": comp_path}


MISSING = object()


def write_manifest(repo, spec_bundle_hash, assets):
    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": 1, "tool_calls": 0,
                       "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
    }
    if assets is not MISSING:
        manifest["assets"] = assets
    manifest["drivers"] = []
    manifest["code_files"] = {}
    manifest["depends_on"] = []
    data = json.dumps(manifest, indent=2)
    write(repo / "gen" / "foo" / ".provenance.json", data)
    write(repo / "verification" / "foo" / ".provenance.json", data)


def log_lines(log):
    if not log.exists():
        return []
    return [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def clear_log(log):
    if log.exists():
        log.unlink()


def check(repo, h="H"):
    return provenance_checker.check_provenance("comp-foo", h, {}, repo)


def test_current_provenance_key_assets_is_exactly_E(tmp_path):
    ctx = build(tmp_path, "s1")
    key = provenance_checker.current_provenance_key("comp-foo", ctx["repo"])
    assert list(field(key, "assets")) == ctx["E"]


def test_matching_manifest_is_a_hit(tmp_path):
    ctx = build(tmp_path, "s2")
    write_manifest(ctx["repo"], "H", ctx["E"])
    result = check(ctx["repo"])
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_changed_definition_misses_with_assets_differ(tmp_path):
    ctx = build(tmp_path, "s3")
    write_manifest(ctx["repo"], "H", ctx["E"])
    ctx["def_path"].write_text("# Asset kind: fake\n\nA changed definition.\n", encoding="utf-8")
    result = check(ctx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_fake_provision_failure_is_environment_unavailable(tmp_path):
    ctx = build(tmp_path, "s4", fake_ok=False, fake_reason="fake needs fakec >= 2")
    write_manifest(ctx["repo"], "H", ctx["E"])
    result = check(ctx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == "fake needs fakec >= 2"


def test_unknown_asset_kind(tmp_path):
    ctx = build(tmp_path, "s5", assets_line="assets: [nokind:static/b.x]")
    write_manifest(ctx["repo"], "H", ctx["E"])
    result = check(ctx["repo"])
    assert field(result, "hit") is False
    assert field(result, "environment_error") == "unknown asset kind: nokind"


def test_python_provision_failure_stops_before_fake(tmp_path):
    reason = "python environment: requirements.lock does not pin pytest"
    ctx = build(tmp_path, "s6", py_ok=False, py_reason=reason)
    write_manifest(ctx["repo"], "H", ctx["E"])
    clear_log(ctx["log"])
    result = check(ctx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == reason
    assert "fake" not in log_lines(ctx["log"])


def test_component_md_removed_assets_is_python_only(tmp_path):
    ctx = build(tmp_path, "s7")
    ctx["comp_path"].unlink()
    key = provenance_checker.current_provenance_key("comp-foo", ctx["repo"])
    assert list(field(key, "assets")) == [ctx["P"]]
    write_manifest(ctx["repo"], "H", [ctx["P"]])
    result = check(ctx["repo"])
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_sealed_component_assets_empty_and_no_provision(tmp_path):
    ctx = build(tmp_path, "s8", sealed=True)
    clear_log(ctx["log"])
    key = provenance_checker.current_provenance_key("comp-foo", ctx["repo"])
    assert list(field(key, "assets")) == []
    assert log_lines(ctx["log"]) == []


@pytest.mark.parametrize("assets", [MISSING, None], ids=["no-field", "null"])
@pytest.mark.parametrize("remove_component", [False, True], ids=["declared", "component-removed"])
def test_manifest_without_assets_misses(tmp_path, assets, remove_component):
    ctx = build(tmp_path, "s9")
    if remove_component:
        ctx["comp_path"].unlink()
    write_manifest(ctx["repo"], "H", assets)
    result = check(ctx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_other_spec_bundle_hash_calls_no_provision(tmp_path):
    ctx = build(tmp_path, "s10")
    write_manifest(ctx["repo"], "OTHER", ctx["E"])
    clear_log(ctx["log"])
    result = check(ctx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert log_lines(ctx["log"]) == []