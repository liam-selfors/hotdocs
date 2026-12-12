# hotdocs-criterion: sha256:c3b13d540bd9b0dc3111a7d32ddabb4471bbece8df425f3cabf98883a38d3437
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
PYTHON_REASON = "python environment: requirements.lock does not pin pytest"
FAKE_REASON = "fake needs fakec >= 2"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def adapter_source(kind, default, guidance, control_path, log_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "KIND = " + repr(kind) + "\n"
        "_CONTROL = " + repr(str(control_path)) + "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_DEFAULT = " + repr(default) + "\n"
        "_GUIDANCE = " + repr(guidance) + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return dict(_GUIDANCE)\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write('provision\\n')\n"
        "    result = json.loads(json.dumps(_DEFAULT))\n"
        "    if os.path.exists(_CONTROL):\n"
        "        with open(_CONTROL, encoding='utf-8') as handle:\n"
        "            override = json.load(handle)\n"
        "        for key in ('ok', 'reason', 'versions', 'lockfile_sha256'):\n"
        "            if key in override:\n"
        "                result[key] = override[key]\n"
        "    return result\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )


ASSEMBLER_SOURCE = (
    "class SpecBundle:\n"
    "    def __init__(self, component_id, spec_bundle_hash, spec_bundle_parts):\n"
    "        self.component_id = component_id\n"
    "        self.spec_bundle_hash = spec_bundle_hash\n"
    "        self.spec = ''\n"
    "        self.interface = ''\n"
    "        self.constraints = ''\n"
    "        self.dependency_interfaces = {}\n"
    "        self.dependency_context = {}\n"
    "        self.dependency_usage = {}\n"
    "        self.vars = {}\n"
    "        self.glossary = ''\n"
    "        self.hint_code = None\n"
    "        self.spec_bundle_parts = spec_bundle_parts\n"
    "\n"
    "    def __getitem__(self, key):\n"
    "        return getattr(self, key)\n"
    "\n"
    "    def get(self, key, default=None):\n"
    "        return getattr(self, key, default)\n"
    "\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    return SpecBundle(component_id, 'sha256:abc', "
    + repr({"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64})
    + ")\n"
)


def scanner_source(version, scan_signature, log_path):
    return (
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(version) + "\n"
        "\n"
        "\n"
        "def scan(" + scan_signature + "):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as handle:\n"
        "        handle.write('scan\\n')\n"
        "    raise RuntimeError('scan must not be called')\n"
    )


class Env:
    pass


def component_md(assets_line=None, sealed=False):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/foo/")
    if assets_line is not None:
        lines.append(assets_line)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def build(tmp_path):
    env = Env()
    repo = tmp_path / "repo"
    side = tmp_path / "side"
    side.mkdir(parents=True)
    repo.mkdir(parents=True)
    env.repo = repo
    env.python_log = side / "python.log"
    env.fake_log = side / "fake.log"
    env.python_control = side / "python.json"
    env.fake_control = side / "fake.json"
    scan_log = side / "scan.log"

    write(
        repo / "gen" / "kind-python" / "kind_python.py",
        adapter_source(
            "python",
            {
                "ok": True,
                "reason": "",
                "versions": {"python": "3.12.4", "packages": PK},
                "lockfile_sha256": None,
                "interpreter": "/fake/python",
            },
            {"generator": "", "test_author": ""},
            env.python_control,
            env.python_log,
        ),
    )
    write(
        repo / "gen" / "kind-fake" / "kind_fake.py",
        adapter_source(
            "fake",
            {
                "ok": True,
                "reason": "",
                "versions": {"fakec": "2.0.0"},
                "lockfile_sha256": None,
            },
            {"generator": "G.", "test_author": "T."},
            env.fake_control,
            env.fake_log,
        ),
    )
    env.definition = repo / "specs" / "architecture" / "asset-kind-fake.md"
    write(env.definition, "# Asset kind fake\n\nA fixed fake kind definition.\n")

    env.component_md = repo / "specs" / "components" / "foo" / "component.md"
    write(env.component_md, component_md("assets: [fake:static/a.fake]"))

    # Dependency stand-ins.
    write(repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", ASSEMBLER_SOURCE)
    write(
        repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "GATE_VERSION = " + repr("cc@1") + "\n",
    )
    write(repo / "gen" / "test-author" / "test_author.py", "GATE_VERSION = " + repr("ta@1") + "\n")
    write(
        repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = " + repr("vo@1") + "\n",
    )
    write(
        repo / "gen" / "license-scanner" / "license_scanner.py",
        scanner_source("ls@1", "component_id, repo_root", scan_log),
    )
    write(
        repo / "gen" / "secret-scanner" / "secret_scanner.py",
        scanner_source("ss@1", "repo_root", scan_log),
    )
    write(
        repo / "gen" / "generator" / "generator.py",
        "GATE_VERSION = " + repr("gen@3") + "\n" + "PROMPT_VERSION = " + repr("v11") + "\n",
    )

    env.manifest = repo / "gen" / "foo" / ".provenance.json"
    return env


def expected_p(env):
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(env.repo / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }


def expected_e(env):
    return [
        expected_p(env),
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(env.definition),
            "adapter_sha256": sha(env.repo / "gen" / "kind-fake" / "kind_fake.py"),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]


_OMIT = object()


def write_manifest(env, assets=_OMIT, spec_bundle_hash="H"):
    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
    }
    if assets is not _OMIT:
        manifest["assets"] = assets
    write(env.manifest, json.dumps(manifest, indent=2))


def calls(path):
    path = Path(path)
    if not path.exists():
        return 0
    return len([line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()])


def clear_logs(env):
    for path in (env.python_log, env.fake_log):
        if path.exists():
            path.unlink()


def check(env):
    return provenance_checker.check_provenance("comp-foo", "H", {}, env.repo)


def test_current_provenance_key_assets_is_exactly_e(tmp_path):
    env = build(tmp_path)
    key = provenance_checker.current_provenance_key("comp-foo", env.repo)
    assert list(field(key, "assets")) == expected_e(env)


def test_manifest_with_e_is_a_hit(tmp_path):
    env = build(tmp_path)
    write_manifest(env, assets=expected_e(env))
    result = check(env)
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_definition_changed_after_manifest_is_assets_differ(tmp_path):
    env = build(tmp_path)
    write_manifest(env, assets=expected_e(env))
    write(env.definition, "# Asset kind fake\n\nThe definition was edited afterwards.\n")
    result = check(env)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_fake_provision_failure_is_its_reason(tmp_path):
    env = build(tmp_path)
    write_manifest(env, assets=expected_e(env))
    write(env.fake_control, json.dumps({"ok": False, "reason": FAKE_REASON}))
    result = check(env)
    assert field(result, "hit") is False
    assert field(result, "reason") == FAKE_REASON


def test_unknown_asset_kind(tmp_path):
    env = build(tmp_path)
    write_manifest(env, assets=expected_e(env))
    write(env.component_md, component_md("assets: [nokind:static/b.x]"))
    result = check(env)
    assert field(result, "hit") is False
    assert field(result, "reason") == "unknown asset kind: nokind"


def test_python_provision_failure_stops_before_fake(tmp_path):
    env = build(tmp_path)
    write_manifest(env, assets=expected_e(env))
    write(env.python_control, json.dumps({"ok": False, "reason": PYTHON_REASON}))
    clear_logs(env)
    result = check(env)
    assert field(result, "hit") is False
    assert field(result, "reason") == PYTHON_REASON
    assert calls(env.fake_log) == 0


def test_component_md_removed_assets_is_p_only(tmp_path):
    env = build(tmp_path)
    env.component_md.unlink()
    key = provenance_checker.current_provenance_key("comp-foo", env.repo)
    assert list(field(key, "assets")) == [expected_p(env)]
    write_manifest(env, assets=[expected_p(env)])
    result = check(env)
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_sealed_component_assets_empty_and_no_provision(tmp_path):
    env = build(tmp_path)
    write(env.component_md, component_md("assets: [fake:static/a.fake]", sealed=True))
    write(env.repo / "legacy" / "foo" / "foo.py", "VALUE = 1\n")
    clear_logs(env)
    key = provenance_checker.current_provenance_key("comp-foo", env.repo)
    assert list(field(key, "assets")) == []
    assert calls(env.python_log) == 0
    assert calls(env.fake_log) == 0


@pytest.mark.parametrize("remove_component", [False, True])
@pytest.mark.parametrize("assets", [_OMIT, None], ids=["no-assets-field", "assets-null"])
def test_manifest_without_assets_is_assets_differ(tmp_path, assets, remove_component):
    env = build(tmp_path)
    if remove_component:
        env.component_md.unlink()
    write_manifest(env, assets=assets)
    result = check(env)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_spec_bundle_hash_differs_calls_no_provision(tmp_path):
    env = build(tmp_path)
    write_manifest(env, assets=expected_e(env), spec_bundle_hash="OTHER")
    clear_logs(env)
    result = check(env)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert calls(env.python_log) == 0
    assert calls(env.fake_log) == 0