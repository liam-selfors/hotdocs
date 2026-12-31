# hotdocs-criterion: sha256:1ddda7314ddc1792e74fa1921c56756072d50c3168feeef57f05a80599983fec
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


def count_calls(log_path):
    p = Path(log_path)
    if not p.is_file():
        return 0
    return len([ln for ln in p.read_text().splitlines() if ln.strip()])


def adapter_common_src():
    return (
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


def python_adapter_src(log_path, ok=True, reason=""):
    return (
        "KIND = 'python'\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "def provision(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('provision\\n')\n"
        "    return {'ok': " + repr(ok) + ", 'reason': " + repr(reason)
        + ", 'versions': {'python': '3.12.4', 'packages': " + repr(PK) + "}"
        + ", 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
        + adapter_common_src()
    )


def fake_adapter_src(log_path, ok=True, reason=""):
    return (
        "KIND = 'fake'\n"
        "def guidance():\n"
        "    return {'generator': 'G.', 'test_author': 'T.'}\n"
        "def provision(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('provision\\n')\n"
        "    return {'ok': " + repr(ok) + ", 'reason': " + repr(reason)
        + ", 'versions': {'fakec': '2.0.0'}, 'lockfile_sha256': None}\n"
        + adapter_common_src()
    )


def assembler_src(log_path):
    return (
        "import json\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "class SpecBundle:\n"
        "    _FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',"
        " 'dependency_interfaces', 'dependency_context', 'dependency_usage', 'vars', 'glossary',"
        " 'hint_code', 'spec_bundle_parts', 'indirect_code', 'testing_hash')\n"
        "    def __init__(self, **kw):\n"
        "        for k in self._FIELDS:\n"
        "            setattr(self, k, kw[k])\n"
        "    def __getitem__(self, k):\n"
        "        if k not in self._FIELDS:\n"
        "            raise KeyError(k)\n"
        "        return getattr(self, k)\n"
        "    def get(self, k, default=None):\n"
        "        return getattr(self, k) if k in self._FIELDS else default\n"
        "    def keys(self):\n"
        "        return list(self._FIELDS)\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'mode': mode}) + '\\n')\n"
        "    return SpecBundle(component_id=component_id, spec_bundle_hash='sha256:abc',"
        " spec='', interface='', constraints='', dependency_interfaces={},"
        " dependency_context={}, dependency_usage={}, vars={}, glossary='', hint_code=None,"
        " spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},"
        " indirect_code={}, testing_hash='sha256:e')\n"
    )


def license_src(log_path):
    return (
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
        "def scan(component_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('scan\\n')\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,"
        " 'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,"
        " 'blocked': False, 'matches': [], 'notified': False,"
        " 'notification_delivery_error': None, 'cache_hit': False}\n"
    )


def secret_src(log_path):
    return (
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def scan(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('scan\\n')\n"
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],"
        " 'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,"
        " 'notification_delivery_error': None, 'cache_hit': False}\n"
    )


def V():
    return {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def L():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def S():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


class Fixture:
    def __init__(self, tmp_path):
        self.repo = tmp_path / "repo"
        self.repo.mkdir()
        self.logs = tmp_path / "logs"
        self.logs.mkdir()
        self.python_log = self.logs / "python.log"
        self.fake_log = self.logs / "fake.log"

        self.python_adapter = self.repo / "gen" / "kind-python" / "kind_python.py"
        self.fake_adapter = self.repo / "gen" / "kind-fake" / "kind_fake.py"
        self.definition = self.repo / "specs" / "architecture" / "asset-kind-fake.md"
        self.component_md = self.repo / "specs" / "components" / "foo" / "component.md"

        self.write_python_adapter()
        self.write_fake_adapter()
        self.write(self.definition, "# Asset kind fake\n\nA fixed fake definition.\n")
        self.write_component("assets: [fake:static/a.fake]\n")
        self.plant_stand_ins()

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def write_python_adapter(self, ok=True, reason=""):
        self.write(self.python_adapter, python_adapter_src(self.python_log, ok, reason))

    def write_fake_adapter(self, ok=True, reason=""):
        self.write(self.fake_adapter, fake_adapter_src(self.fake_log, ok, reason))

    def write_component(self, extra_lines):
        self.write(
            self.component_md,
            "---\n"
            "id: comp-foo\n"
            "title: Foo\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "depends_on: []\n"
            + extra_lines
            + "---\n\n# Foo\n",
        )

    def plant_stand_ins(self):
        gen = self.repo / "gen"
        self.write(
            gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
            assembler_src(self.logs / "assemble.log"),
        )
        self.write(
            self.repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
            "GATE_VERSION = 'cc@1'\n",
        )
        self.write(gen / "test-author" / "test_author.py", "GATE_VERSION = 'ta@1'\n")
        self.write(
            gen / "verifier-orchestrator" / "verifier_orchestrator.py",
            "GATE_VERSION = 'vo@1'\n",
        )
        self.write(
            gen / "license-scanner" / "license_scanner.py",
            license_src(self.logs / "license.log"),
        )
        self.write(
            gen / "secret-scanner" / "secret_scanner.py",
            secret_src(self.logs / "secret.log"),
        )
        self.write(
            gen / "generator" / "generator.py",
            "GATE_VERSION = 'gen@3'\nPROMPT_VERSION = 'v11'\n",
        )

    def P(self):
        return {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": sha_of(self.python_adapter),
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
        }

    def F(self):
        return {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha_of(self.definition),
            "adapter_sha256": sha_of(self.fake_adapter),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }

    def E(self):
        return [self.P(), self.F()]

    def write_manifest(self, spec_bundle_hash="H", assets="__absent__", drop_assets=False):
        manifest = {
            "spec_bundle_hash": spec_bundle_hash,
            "spec_bundle_parts": None,
            "model_pin": None,
            "prompt_version": None,
            "retry_feedback": None,
            "generation": {
                "mode": "single",
                "generator_version": None,
                "transcript_sha256": None,
                "turns": None,
                "tool_calls": None,
                "isolation": None,
            },
            "attempts": 1,
            "attempt_history": [],
            "pipeline_version": "v1",
            "gate_versions": {},
            "provenance_hit": False,
            "generated_at": "2026-01-01T00:00:00Z",
            "verification_run_id": "foo-attempt-1",
            "verification_report": V(),
            "license_scan": L(),
            "secret_scan": S(),
            "assets": assets,
            "drivers": [],
            "code_files": {},
            "depends_on": [],
            "indirect_code": None,
            "testing_hash": None,
        }
        if drop_assets:
            del manifest["assets"]
        text = json.dumps(manifest, indent=2)
        self.write(self.repo / "gen" / "foo" / ".provenance.json", text)
        self.write(self.repo / "verification" / "foo" / ".provenance.json", text)

    def check(self):
        return provenance_checker.check_provenance("comp-foo", "H", {}, self.repo)


@pytest.fixture
def fx(tmp_path):
    return Fixture(tmp_path)


def test_current_key_assets_is_E(fx):
    key = provenance_checker.current_provenance_key("comp-foo", fx.repo)
    assert field(key, "assets") == fx.E()


def test_matching_manifest_hits(fx):
    fx.write_manifest(assets=fx.E())
    result = fx.check()
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_changed_definition_misses_with_assets_differ(fx):
    fx.write_manifest(assets=fx.E())
    fx.write(fx.definition, "# Asset kind fake\n\nA changed definition.\n")
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_fake_provision_fails_is_environment_unavailable(fx):
    fx.write_manifest(assets=fx.E())
    fx.write_fake_adapter(ok=False, reason="fake needs fakec >= 2")
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == "fake needs fakec >= 2"


def test_unknown_kind_environment_error(fx):
    fx.write_manifest(assets=fx.E())
    fx.write_component("assets: [nokind:static/b.x]\n")
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "environment_error") == "unknown asset kind: nokind"


def test_python_provision_fails_and_fake_not_called(fx):
    fx.write_manifest(assets=fx.E())
    reason = "python environment: requirements.lock does not pin pytest"
    fx.write_python_adapter(ok=False, reason=reason)
    before = count_calls(fx.fake_log)
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == reason
    assert count_calls(fx.fake_log) == before


def test_absent_component_md_assets_is_P_and_hits(fx):
    fx.component_md.unlink()
    key = provenance_checker.current_provenance_key("comp-foo", fx.repo)
    assert field(key, "assets") == [fx.P()]
    fx.write_manifest(assets=[fx.P()])
    result = fx.check()
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_sealed_component_assets_empty_and_no_provision(fx):
    fx.write_component("assets: [fake:static/a.fake]\nsealed: true\n")
    py_before = count_calls(fx.python_log)
    fake_before = count_calls(fx.fake_log)
    key = provenance_checker.current_provenance_key("comp-foo", fx.repo)
    assert field(key, "assets") == []
    assert count_calls(fx.python_log) == py_before
    assert count_calls(fx.fake_log) == fake_before


@pytest.mark.parametrize("drop_assets", [True, False], ids=["no-assets-field", "assets-null"])
@pytest.mark.parametrize("remove_component", [False, True], ids=["with-component-md", "no-component-md"])
def test_manifest_without_assets_misses(fx, drop_assets, remove_component):
    if remove_component:
        fx.component_md.unlink()
    if drop_assets:
        fx.write_manifest(drop_assets=True)
    else:
        fx.write_manifest(assets=None)
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_other_spec_bundle_hash_misses_before_provision(fx):
    fx.write_manifest(spec_bundle_hash="OTHER", assets=fx.E())
    py_before = count_calls(fx.python_log)
    fake_before = count_calls(fx.fake_log)
    result = fx.check()
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert count_calls(fx.python_log) == py_before
    assert count_calls(fx.fake_log) == fake_before