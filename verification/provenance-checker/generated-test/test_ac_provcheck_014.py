# hotdocs-criterion: sha256:9d3c268ee7a6a4c7cb7e4d4506679570fe47be2718291cda1a8b0334682b0723
import hashlib
import json
import sys
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
PY_FAIL_REASON = "python environment: requirements.lock does not pin pytest"
FAKE_FAIL_REASON = "fake needs fakec >= 2"
DEFAULT_ASSETS_LINE = "assets: [fake:static/a.fake]"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def calls(log):
    log = Path(log)
    if not log.exists():
        return []
    return [line for line in log.read_text().splitlines() if line.strip()]


@pytest.fixture(autouse=True)
def _no_bytecode(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def python_adapter_source(log, ok=True, reason=""):
    interpreter = "/fake/python" if ok else None
    return (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(" + repr(str(log)) + ", 'a') as f:\n"
        "        f.write('python\\n')\n"
        "    return {'ok': " + repr(ok) + ", 'reason': " + repr(reason) + ", "
        "'versions': {'python': '3.12.4', 'packages': " + repr(PK) + "}, "
        "'lockfile_sha256': None, 'interpreter': " + repr(interpreter) + "}\n"
    )


def fake_adapter_source(log, ok=True, reason=""):
    return (
        "KIND = 'fake'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "\n"
        "def provision(repo_root):\n"
        "    with open(" + repr(str(log)) + ", 'a') as f:\n"
        "        f.write('fake\\n')\n"
        "    return {'ok': " + repr(ok) + ", 'reason': " + repr(reason) + ", "
        "'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
    )


def component_md(assets_line=DEFAULT_ASSETS_LINE, sealed=False):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
    )
    if assets_line:
        text += assets_line + "\n"
    if sealed:
        text += "sealed: true\n"
    text += "---\n\n# Foo\n\n## Purpose\n\nA fixture component.\n"
    return text


def plant_stand_ins(repo, logs):
    stand_log = logs / "stand_ins.log"
    write(
        repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "class _Bundle:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "    def __getitem__(self, key):\n"
        "        return self.__dict__[key]\n"
        "    def get(self, key, default=None):\n"
        "        return self.__dict__.get(key, default)\n"
        "    def keys(self):\n"
        "        return self.__dict__.keys()\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(" + repr(str(stand_log)) + ", 'a') as f:\n"
        "        f.write('assemble ' + repr((component_id, str(repo_root), mode)) + '\\n')\n"
        "    return _Bundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash='sha256:abc',\n"
        "        spec='', interface='', constraints='',\n"
        "        dependency_interfaces={}, dependency_context={},\n"
        "        dependency_usage={}, vars={}, glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts={'spec': " + repr("sha256:" + "b" * 64)
        + ", 'dependency_code': " + repr("sha256:" + "c" * 64) + "},\n"
        "    )\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return _Bundle(\n"
        "        component_id=component_id, criterion_id=criterion_id,\n"
        "        covers='', criterion_text='', requirement_text='',\n"
        "        interface='', glossary='', dependency_interfaces={}, testing='',\n"
        "    )\n",
    )
    write(
        repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "GATE_VERSION = 'cc@1'\n",
    )
    write(repo / "gen" / "test-author" / "test_author.py", "GATE_VERSION = 'ta@1'\n")
    write(
        repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = 'vo@1'\n",
    )
    write(
        repo / "gen" / "license-scanner" / "license_scanner.py",
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    with open(" + repr(str(stand_log)) + ", 'a') as f:\n"
        "        f.write('license scan\\n')\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1',\n"
        "            'evaluated': False, 'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None, 'block_threshold': None,\n"
        "            'blocked': False, 'matches': [], 'notified': False,\n"
        "            'notification_delivery_error': None, 'cache_hit': False}\n",
    )
    write(
        repo / "gen" / "secret-scanner" / "secret_scanner.py",
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(" + repr(str(stand_log)) + ", 'a') as f:\n"
        "        f.write('secret scan\\n')\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False,\n"
        "            'matches': [], 'allowed': [], 'unused_allowlist_entries': [],\n"
        "            'notified': False, 'notification_delivery_error': None,\n"
        "            'cache_hit': False}\n",
    )
    write(
        repo / "gen" / "generator" / "generator.py",
        "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n",
    )


def build(tmp_path, py_ok=True, py_reason="", fake_ok=True, fake_reason="",
          assets_line=DEFAULT_ASSETS_LINE, sealed=False):
    repo = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    repo.mkdir(parents=True, exist_ok=True)
    py_log = logs / "python_provision.log"
    fake_log = logs / "fake_provision.log"
    write(repo / "gen" / "kind-python" / "kind_python.py",
          python_adapter_source(py_log, py_ok, py_reason))
    write(repo / "gen" / "kind-fake" / "kind_fake.py",
          fake_adapter_source(fake_log, fake_ok, fake_reason))
    write(repo / "specs" / "architecture" / "asset-kind-fake.md",
          "# Asset kind: fake\n\nA fixed fake definition.\n")
    write(repo / "specs" / "components" / "foo" / "component.md",
          component_md(assets_line, sealed))
    plant_stand_ins(repo, logs)
    return {"repo": repo, "py_log": py_log, "fake_log": fake_log}


def expected_p(repo):
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(repo / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }


def expected_e(repo):
    return [
        expected_p(repo),
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(repo / "specs" / "architecture" / "asset-kind-fake.md"),
            "adapter_sha256": sha(repo / "gen" / "kind-fake" / "kind_fake.py"),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]


_OMIT = object()


def write_manifest(repo, assets=_OMIT, spec_bundle_hash="H"):
    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
    }
    if assets is not _OMIT:
        manifest["assets"] = assets
    write(repo / "gen" / "foo" / ".provenance.json", json.dumps(manifest))


def check(repo):
    return provenance_checker.check_provenance("comp-foo", "H", {}, repo)


def test_current_key_assets_is_exactly_e(tmp_path):
    fx = build(tmp_path)
    key = provenance_checker.current_provenance_key("comp-foo", fx["repo"])
    assert field(key, "assets") == expected_e(fx["repo"])


def test_manifest_with_e_is_a_hit(tmp_path):
    fx = build(tmp_path)
    write_manifest(fx["repo"], expected_e(fx["repo"]))
    result = check(fx["repo"])
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_changed_definition_bytes_is_assets_differ(tmp_path):
    fx = build(tmp_path)
    write_manifest(fx["repo"], expected_e(fx["repo"]))
    definition = fx["repo"] / "specs" / "architecture" / "asset-kind-fake.md"
    definition.write_text(definition.read_text() + "\nChanged after the manifest.\n")
    result = check(fx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_fake_provision_failure_is_its_reason(tmp_path):
    fx = build(tmp_path)
    write_manifest(fx["repo"], expected_e(fx["repo"]))
    write(fx["repo"] / "gen" / "kind-fake" / "kind_fake.py",
          fake_adapter_source(fx["fake_log"], False, FAKE_FAIL_REASON))
    result = check(fx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == FAKE_FAIL_REASON


def test_unknown_asset_kind(tmp_path):
    fx = build(tmp_path)
    write_manifest(fx["repo"], expected_e(fx["repo"]))
    write(fx["repo"] / "specs" / "components" / "foo" / "component.md",
          component_md("assets: [nokind:static/b.x]"))
    result = check(fx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "unknown asset kind: nokind"


def test_python_provision_failure_stops_before_fake(tmp_path):
    fx = build(tmp_path)
    write_manifest(fx["repo"], expected_e(fx["repo"]))
    write(fx["repo"] / "gen" / "kind-python" / "kind_python.py",
          python_adapter_source(fx["py_log"], False, PY_FAIL_REASON))
    result = check(fx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == PY_FAIL_REASON
    assert calls(fx["fake_log"]) == []


def test_component_md_removed_assets_is_p_only(tmp_path):
    fx = build(tmp_path)
    (fx["repo"] / "specs" / "components" / "foo" / "component.md").unlink()
    key = provenance_checker.current_provenance_key("comp-foo", fx["repo"])
    p = expected_p(fx["repo"])
    assert field(key, "assets") == [p]
    write_manifest(fx["repo"], [p])
    result = check(fx["repo"])
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_sealed_component_assets_empty_and_no_provision(tmp_path):
    fx = build(tmp_path, sealed=True)
    key = provenance_checker.current_provenance_key("comp-foo", fx["repo"])
    assert field(key, "assets") == []
    assert calls(fx["py_log"]) == []
    assert calls(fx["fake_log"]) == []


@pytest.mark.parametrize("assets", [_OMIT, None], ids=["absent", "null"])
@pytest.mark.parametrize("remove_component_md", [False, True], ids=["declared", "removed"])
def test_manifest_without_assets_is_assets_differ(tmp_path, assets, remove_component_md):
    fx = build(tmp_path)
    if remove_component_md:
        (fx["repo"] / "specs" / "components" / "foo" / "component.md").unlink()
    write_manifest(fx["repo"], assets)
    result = check(fx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_spec_bundle_hash_differs_calls_no_provision(tmp_path):
    fx = build(tmp_path)
    write_manifest(fx["repo"], expected_e(fx["repo"]), spec_bundle_hash="OTHER")
    result = check(fx["repo"])
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert calls(fx["py_log"]) == []
    assert calls(fx["fake_log"]) == []