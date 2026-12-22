# hotdocs-criterion: sha256:a0a8cbde2f5e84c1a321976f8fc2f23fb8e449be14b03e876d93eed07c7b3ff8
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline leaves
gen/<component>/ holding only what generation wrote plus the provenance
manifest, with every gate passing and no human edit in between."""

import json
import os
import subprocess
import sys
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"
SLUG = "foo"
MODEL = "claude-sonnet-5"
BUNDLE_HASH = "sha256:" + "a" * 64
PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

GENERATED_FILES = {
    "foo.py": 'def greet(name):\n    return "hello " + name\n',
    "data/greeting.txt": "hello\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


COMMON = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _log(line):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
    "\n"
    "def _slug(component_id):\n"
    "    if component_id.startswith('comp-'):\n"
    "        return component_id[len('comp-'):]\n"
    "    return component_id\n"
    "\n"
    "\n"
    "def _get(value, name, default=None):\n"
    "    if isinstance(value, dict):\n"
    "        return value.get(name, default)\n"
    "    return getattr(value, name, default)\n"
    "\n"
    "\n"
)

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@3.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.2.0+v12",
}

PYTHON_ASSET = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:" + "d" * 64,
    "versions": {"python": "3.14.6"},
    "lockfile_sha256": None,
}


def _header(log):
    return "LOG = " + repr(str(log)) + "\n" + COMMON


def _fake_sources(log):
    h = _header(log)
    sources = {}

    sources["provenance-checker"] = h + (
        "import types\n"
        "HASH = " + repr(BUNDLE_HASH) + "\n"
        "PARTS = " + repr(PARTS) + "\n"
        "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        "ASSET = " + repr(PYTHON_ASSET) + "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash=HASH,\n"
        "        spec_bundle_parts=dict(PARTS),\n"
        "        gate_versions=dict(GATE_VERSIONS),\n"
        "        assets=[dict(ASSET)],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )

    sources["spec-reviewer"] = h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions ' + component_id)\n"
        "    return []\n"
    )

    sources["spec-bundle-assembler"] = h + (
        "HASH = " + repr(BUNDLE_HASH) + "\n"
        "PARTS = " + repr(PARTS) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble ' + component_id + ' ' + mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': HASH,\n"
        "        'spec': 'Foo greets people.',\n"
        "        'interface': 'greet(name: str) -> str',\n"
        "        'constraints': 'No network.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': dict(PARTS),\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-FOO-001',\n"
        "        'criterion_text': 'Given a name When greeted Then hello',\n"
        "        'requirement_text': 'Greets by name.',\n"
        "        'interface': 'greet(name: str) -> str',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n"
    )

    sources["generation-loop"] = h + (
        "import dataclasses\n"
        "FILES = " + repr(GENERATED_FILES) + "\n"
        "HASH = " + repr(BUNDLE_HASH) + "\n"
        "ASSET = " + repr(PYTHON_ASSET) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class AttemptLoopResult:\n"
        "    passed: bool\n"
        "    stop_reason: str\n"
        "    attempts: list\n"
        "    generation_result: object\n"
        "    verification_report: object\n"
        "    surface_report: object\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'passed': self.passed, 'stop_reason': self.stop_reason,\n"
        "                'attempts': list(self.attempts),\n"
        "                'generation_result': self.generation_result,\n"
        "                'verification_report': self.verification_report,\n"
        "                'surface_report': self.surface_report}\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    def test_author(bundle):\n"
        "        return {'component_id': 'comp-foo', 'criterion_id': 'AC-FOO-001', 'model': model,\n"
        "                'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "                'file': {'path': 'verification/foo/generated-test/test_ac_foo_001.py',\n"
        "                         'content': 'def test_x():\\n    pass\\n'},\n"
        "                'model_call_error': None, 'repair_attempts': 0, 'probe_findings': []}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': 'ok'}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    if mode not in ('single', 'agentic') or max_attempts < 1:\n"
        "        raise ValueError('bad arguments')\n"
        "    code_dir = Path(repo_root) / 'gen' / _slug(component_id)\n"
        "    for rel in sorted(FILES):\n"
        "        target = code_dir / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_bytes(FILES[rel].encode('utf-8'))\n"
        "    _log('run_attempts ' + component_id + ' ' + json.dumps(sorted(FILES)))\n"
        "    generation_result = {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': HASH,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': dict(FILES),\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': mode,\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    verification_report = {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001',\n"
        "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-FOO-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 1,\n"
        "        'mutation_killed': 1,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [dict(ASSET)],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "    surface_report = {'ok': True, 'findings': []}\n"
        "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "               'failed_requirements': [], 'transcript_sha256': None,\n"
        "               'reauthored_tests': []}\n"
        "    if on_attempt is not None:\n"
        "        on_attempt(attempt, generation_result, verification_report)\n"
        "    return AttemptLoopResult(True, 'passed', [attempt], generation_result,\n"
        "                             verification_report, surface_report)\n"
    )

    sources["provenance-tracker"] = h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record ' + component_id)\n"
        "    return None\n"
    )

    sources["license-scanner"] = h + (
        "GV = 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "def gate_version(repo_root):\n"
        "    return GV\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan ' + component_id)\n"
        "    return {'component_id': component_id, 'gate_version': GV,\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n"
    )

    sources["secret-scanner"] = h + (
        "GV = 'secret_scanner@0.0.0'\n"
        "def gate_version(repo_root):\n"
        "    return GV\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'repo', 'gate_version': GV, 'flagged': False, 'matches': []}\n"
    )

    sources["provenance-writer"] = h + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    gen_result = _get(inputs, 'generation_result')\n"
        "    report = _get(inputs, 'verification_report')\n"
        "    files = _get(gen_result, 'files') or {}\n"
        "    if files and report is None:\n"
        "        raise MissingInputError('verification_report')\n"
        "    attempts = _get(inputs, 'attempts') or 0\n"
        "    slug = _slug(component_id)\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': _get(gen_result, 'spec_bundle_hash'),\n"
        "        'spec_bundle_parts': _get(inputs, 'spec_bundle_parts'),\n"
        "        'model_pin': _get(gen_result, 'model'),\n"
        "        'prompt_version': _get(gen_result, 'prompt_version'),\n"
        "        'retry_feedback': _get(gen_result, 'retry_feedback'),\n"
        "        'generation': {'mode': _get(gen_result, 'mode') or 'single',\n"
        "                       'generator_version': 'generator@3.2.0+v12',\n"
        "                       'transcript_sha256': _get(gen_result, 'transcript_sha256'),\n"
        "                       'turns': _get(gen_result, 'turns'),\n"
        "                       'tool_calls': _get(gen_result, 'tool_calls'),\n"
        "                       'isolation': _get(gen_result, 'isolation')},\n"
        "        'attempts': attempts,\n"
        "        'attempt_history': [],\n"
        "        'pipeline_version': 'v1',\n"
        "        'gate_versions': dict(_get(inputs, 'gate_versions') or {}),\n"
        "        'provenance_hit': bool(_get(inputs, 'provenance_hit')),\n"
        "        'generated_at': '2026-01-01T00:00:00Z',\n"
        "        'verification_run_id': slug + '-attempt-' + str(attempts),\n"
        "        'verification_report': report,\n"
        "        'license_scan': _get(inputs, 'license_scan_result'),\n"
        "        'secret_scan': _get(inputs, 'secret_scan_result'),\n"
        "        'assets': list(_get(report, 'assets') or []),\n"
        "        'drivers': list(_get(report, 'drivers') or []),\n"
        "    }\n"
        "    text = json.dumps(manifest, indent=2, default=str) + '\\n'\n"
        "    for top in ('gen', 'verification'):\n"
        "        target = Path(repo_root) / top / slug / '.provenance.json'\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(text, encoding='utf-8')\n"
        "    _log('write_provenance ' + component_id)\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance ' + component_id)\n"
    )
    return sources


def _build_fixture(repo_root, log):
    comp = repo_root / "specs" / "components" / SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Greets people by name.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n`greet(name)` MUST return `hello ` followed by `name`.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven the name \"ann\"\nWhen greet is called\n"
        "Then the result is \"hello ann\"\n```\n",
    )
    _write(comp / "interface" / "library.md", "# Library\n\n```\ngreet(name: str) -> str\n```\n")
    _write(comp / "constraints.md", "# Constraints\n\nNo network access.\n")

    for dep_slug, source in _fake_sources(log).items():
        module = dep_slug.replace("-", "_")
        _write(repo_root / "gen" / dep_slug / (module + ".py"), source)


def _listing(code_dir):
    out = set()
    for p in code_dir.rglob("*"):
        rel = p.relative_to(code_dir)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file() or p.is_symlink():
            out.add(rel.as_posix())
    return out


def test_cs_zero_edit_001_gen_holds_only_generated_files_and_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build_fixture(repo_root, log)

    code_dir = repo_root / "gen" / SLUG
    assert not code_dir.exists()

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    assert any(c.startswith("run_attempts " + COMPONENT_ID) for c in calls), calls
    assert ("write_provenance " + COMPONENT_ID) in calls, calls

    # Every gate passed: nothing blocked, verification, license and secret scans clean.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "provenance_hit") is False
    assert field(result, "contradictions") == []
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is False
    assert field(field(result, "secret_scan"), "flagged") is False

    # gen/<component>/ holds exactly the files generation wrote plus the manifest.
    expected = set(GENERATED_FILES) | {".provenance.json"}
    assert _listing(code_dir) == expected

    # Each generated file is byte-for-byte what generation wrote: no edit in between.
    for rel, content in GENERATED_FILES.items():
        assert (code_dir / rel).read_bytes() == content.encode("utf-8")

    manifest = json.loads((code_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == BUNDLE_HASH
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"

    # A __pycache__ that Python writes on import is no one's file and is ignored.
    env = dict(os.environ)
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    env["PYTHONPATH"] = str(code_dir)
    proc = subprocess.run(
        [sys.executable, "-c", "import foo; assert foo.greet('ann') == 'hello ann'"],
        cwd=str(code_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    assert _listing(code_dir) == expected