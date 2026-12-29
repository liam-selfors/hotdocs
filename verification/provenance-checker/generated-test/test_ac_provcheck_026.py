# hotdocs-criterion: sha256:1b10dfa5cd83b6958cb842d9a4086b20313dfaaed16267f16cbcf3f0fb0dfde1
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _assembler_source(log_path):
    return (
        "import json\n"
        "from dataclasses import dataclass, field as dc_field\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "@dataclass\n"
        "class SpecBundle:\n"
        "    component_id: str\n"
        "    spec_bundle_hash: str\n"
        "    spec: str\n"
        "    interface: str\n"
        "    constraints: str\n"
        "    dependency_interfaces: dict = dc_field(default_factory=dict)\n"
        "    dependency_context: dict = dc_field(default_factory=dict)\n"
        "    dependency_usage: dict = dc_field(default_factory=dict)\n"
        "    vars: dict = dc_field(default_factory=dict)\n"
        "    glossary: str = ''\n"
        "    hint_code: object = None\n"
        "    spec_bundle_parts: dict = dc_field(default_factory=dict)\n"
        "    indirect_code: dict = dc_field(default_factory=dict)\n"
        "    testing_hash: str = ''\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        try:\n"
        "            return getattr(self, key)\n"
        "        except AttributeError:\n"
        "            raise KeyError(key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "    def keys(self):\n"
        "        return list(self.__dataclass_fields__.keys())\n"
        "\n"
        "@dataclass\n"
        "class CriterionBundle:\n"
        "    component_id: str\n"
        "    criterion_id: str\n"
        "    covers: str\n"
        "    criterion_text: str\n"
        "    requirement_text: str\n"
        "    interface: str\n"
        "    glossary: str\n"
        "    dependency_interfaces: dict = dc_field(default_factory=dict)\n"
        "    testing: str = ''\n"
        "    fixtures: dict = dc_field(default_factory=dict)\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'repo_root': str(repo_root), 'mode': mode}) + '\\n')\n"
        "    return SpecBundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=" + repr("sha256:abc") + ",\n"
        "        spec='',\n"
        "        interface='',\n"
        "        constraints='',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts=" + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + ",\n"
        "        indirect_code=" + repr({"ledger": "sha256:l"}) + ",\n"
        "        testing_hash=" + repr("sha256:t") + ",\n"
        "    )\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return CriterionBundle(component_id=component_id, criterion_id=criterion_id,\n"
        "        covers='', criterion_text='', requirement_text='', interface='', glossary='')\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    return {}\n"
    )


def _scanner_log_lines(log_path, name):
    return (
        "def _record(*args, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(" + repr(name) + " + '\\n')\n"
    )


def _plant(repo_root, log_dir):
    # spec-bundle-assembler
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _assembler_source(log_dir / "assemble.log"),
    )
    # criterion-compiler (sealed, fixed path)
    _write(
        repo_root / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "from dataclasses import dataclass, field as dc_field\n"
        "GATE_VERSION = " + repr("cc@1") + "\n"
        "\n"
        "@dataclass\n"
        "class CompileReport:\n"
        "    outputs: list = dc_field(default_factory=list)\n"
        "    gate_version: str = GATE_VERSION\n"
        "    summary: dict = dc_field(default_factory=dict)\n"
        "\n"
        "@dataclass\n"
        "class ParsedCriterion:\n"
        "    criterion_id: str = ''\n"
        "    covers: str = ''\n"
        "    kind: str = ''\n"
        "    gherkin: str = ''\n"
        "    file: str = ''\n"
        "\n"
        "@dataclass\n"
        "class InterfaceSurface:\n"
        "    functions: dict = dc_field(default_factory=dict)\n"
        "    types: dict = dc_field(default_factory=dict)\n"
        "    module_name: str = ''\n"
        "\n"
        + _scanner_log_lines(log_dir / "scans.log", "compile")
        + "\n"
        "def compile(component_id, repo_root, target='pytest', out_dir=None):\n"
        "    _record()\n"
        "    return CompileReport(outputs=[], gate_version=GATE_VERSION,\n"
        "        summary={'compiled': 0, 'errors': 0, 'skipped_non_compiled_kind': 0})\n"
        "\n"
        "def compile_criterion(criterion, surface=None):\n"
        "    _record()\n"
        "    return {'status': 'error', 'message': 'line 1: stand-in'}\n",
    )
    # test-author
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = " + repr("ta@1") + "\n"
        + _scanner_log_lines(log_dir / "scans.log", "author_test")
        + "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _record()\n"
        "    return {'component_id': '', 'criterion_id': '', 'model': model, 'seed': seed,\n"
        "        'prompt_version': 'v1', 'cache_hit': False, 'file': None,\n"
        "        'model_call_error': None, 'repair_attempts': 0, 'probe_findings': []}\n",
    )
    # verifier-orchestrator
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = " + repr("vo@1") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + _scanner_log_lines(log_dir / "scans.log", "verify")
        + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _record()\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "        'interface_drift': False, 'interface_drift_findings': [], 'mutation_score': 1.0,\n"
        "        'mutation_error': None, 'mutation_threshold': 0.8, 'mutation_mutants': 10,\n"
        "        'mutation_killed': 10, 'mutation_survivors': [], 'assets': [], 'drivers': [],\n"
        "        'containment': 'contained by the caller', 'overall': 'pass'}\n",
    )
    # license-scanner
    _write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        _scanner_log_lines(log_dir / "scans.log", "license_scan")
        + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ls@1") + "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _record()\n"
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,\n"
        "        'reason': 'no-reference-corpus', 'similarity_score': None, 'block_threshold': None,\n"
        "        'blocked': False, 'matches': [], 'notified': False,\n"
        "        'notification_delivery_error': None, 'cache_hit': False}\n",
    )
    # secret-scanner
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _scanner_log_lines(log_dir / "scans.log", "secret_scan")
        + "\n"
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "\n"
        "def _result(scope):\n"
        "    return {'scope': scope, 'gate_version': 'ss@1', 'flagged': False, 'matches': [],\n"
        "        'allowed': [], 'digests': [], 'unused_allowlist_entries': [], 'notified': False,\n"
        "        'notification_delivery_error': None, 'cache_hit': False}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _record()\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _record()\n"
        "    return _result('precommit')\n"
        "\n"
        "def propose(repo_root):\n"
        "    _record()\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n",
    )
    # generator
    _write(
        repo_root / "gen" / "generator" / "generator.py",
        "GATE_VERSION = " + repr("gen@3") + "\n"
        "PROMPT_VERSION = " + repr("v11") + "\n"
        + _scanner_log_lines(log_dir / "scans.log", "generate")
        + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _record()\n"
        "    raise RuntimeError('stand-in generate must not be called')\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _record()\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    _record()\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n",
    )
    # fake python adapter
    pk = "sha256:" + "a" * 64
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": pk},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return " + repr({"names": []}) + "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n",
    )
    # component.md
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )


def test_ac_provcheck_026_key_carries_bundle_indirect_code_and_testing_hash(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    _plant(repo_root, log_dir)

    k = provenance_checker.current_provenance_key("comp-foo", repo_root)

    # assemble stand-in actually ran
    assemble_log = log_dir / "assemble.log"
    assert assemble_log.is_file()
    calls = [json.loads(line) for line in assemble_log.read_text(encoding="utf-8").splitlines() if line]
    assert len(calls) >= 1

    indirect_code = field(k, "indirect_code")
    assert indirect_code == {"ledger": "sha256:l"}
    assert type(indirect_code) is dict
    assert field(k, "testing_hash") == "sha256:t"