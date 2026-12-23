# hotdocs-criterion: sha256:b28ff75007fe3ff60fc5ca0c6bfa3c4570c08ea9c1a1ef41b7b0aba6c9de244a
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline leaves gen/<component>/
holding only what generation wrote plus the provenance manifest, with every gate
passing and no human edit in between.

The pipeline step that produces gen/<component>/ is component-gate-runner's
run_component_gates. Its dependencies are faked as flat modules under a fresh
temporary repo_root. The fake generation-loop plays "generation" and writes the
component's files. The fake provenance-writer writes the manifest. The test makes
no edit of its own to gen/<component>/ between those writes and its assertions.
"""

import json
import os
from pathlib import Path

import component_gate_runner


SLUG = "foo"
COMPONENT_ID = "comp-" + SLUG
MODEL = "claude-sonnet-5"
SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@3.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.2.0+v12",
}
GENERATED_FILES = {
    "foo.py": "def slug(text):\n    return text.strip().lower().replace(' ', '-')\n",
    "helpers/table.txt": "alpha\nbeta\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-ZERO-EDIT]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Turns text into a slug.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\nslug lowercases and hyphenates its input.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the text \" Hello World \"\n"
        "When slug is called\n"
        "Then the result is \"hello-world\"\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nslug(text: str) -> str\n```\n")
    write(comp / "constraints.md", "# Constraints\n\nNo network access.\n")
    write(
        repo_root / "specs" / "product" / "P-ZERO-EDIT.md",
        "---\n"
        "id: P-ZERO-EDIT\n"
        "title: Zero-Human-Edit Merge\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Zero-Human-Edit Merge\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")


def log_prelude(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def build_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    prelude = log_prelude(log_path)

    write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_BUNDLE_HASH\n"
        "        self.spec_bundle_parts = dict(SPEC_BUNDLE_PARTS)\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + '0' * 64,\n"
        "                        'versions': {'python': '3.14.6', 'packages': 'sha256:' + '1' * 64},\n"
        "                        'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log(['current_sealed_key', component_id])\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log(['current_provenance_key', component_id])\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log(['check_provenance', component_id])\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log(['check_sealed_provenance', component_id])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log(['open_contradictions', component_id])\n"
        "    return []\n",
    )

    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prelude
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log(['assemble', component_id, mode])\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_BUNDLE_HASH,\n"
        "            'spec': 'Turns text into a slug.', 'interface': 'slug(text: str) -> str',\n"
        "            'constraints': 'No network access.', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
        "            'glossary': '', 'hint_code': None, 'spec_bundle_parts': dict(SPEC_BUNDLE_PARTS)}\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log(['assemble_criterion', component_id, criterion_id])\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n",
    )

    write(
        gen / "generation-loop" / "generation_loop.py",
        prelude
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log(['make_closures', model])\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': 'ok'}\n"
        "    return (test_author, judge)\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    out = Path(repo_root) / 'gen' / slug\n"
        "    for rel, text in FILES.items():\n"
        "        target = out / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        with open(target, 'w', encoding='utf-8', newline='') as fh:\n"
        "            fh.write(text)\n"
        "    _log(['run_attempts', component_id, sorted(FILES)])\n"
        "    generation_result = {\n"
        "        'component_id': component_id, 'spec_bundle_hash': SPEC_BUNDLE_HASH, 'model': model,\n"
        "        'prompt_version': 'v12', 'cache_hit': False, 'files': dict(FILES),\n"
        "        'model_call_error': None, 'refused': None, 'retry_feedback': retry_feedback,\n"
        "        'mode': mode, 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "        'isolation': None}\n"
        "    verification_report = {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'generated-test',\n"
        "                      'result': 'pass'}],\n"
        "        'requirement_results': {'R-FOO-001': 'pass'},\n"
        "        'interface_drift': False, 'interface_drift_findings': [],\n"
        "        'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 2, 'mutation_killed': 2, 'mutation_survivors': [],\n"
        "        'assets': [], 'drivers': [], 'overall': 'pass'}\n"
        "    surface_report = {'ok': True, 'findings': []}\n"
        "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "               'failed_requirements': [], 'transcript_sha256': None,\n"
        "               'reauthored_tests': []}\n"
        "    if on_attempt is not None:\n"
        "        on_attempt(attempt, generation_result, verification_report)\n"
        "    return {'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
        "            'generation_result': generation_result,\n"
        "            'verification_report': verification_report,\n"
        "            'surface_report': surface_report}\n",
    )

    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log(['write_attempt_record', component_id])\n"
        "    return None\n",
    )

    write(
        gen / "license-scanner" / "license_scanner.py",
        prelude
        + "GATE_VERSION = 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return GATE_VERSION\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log(['license_scan', component_id])\n"
        "    return {'component_id': component_id, 'gate_version': GATE_VERSION,\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "GATE_VERSION = 'secret_scanner@0.0.0'\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return GATE_VERSION\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log(['secret_scan'])\n"
        "    return {'scope': 'repo', 'gate_version': GATE_VERSION, 'flagged': False, 'matches': []}\n",
    )

    write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def _get(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
        "\n"
        "def _plain(value):\n"
        "    if value is None or isinstance(value, (str, int, float, bool, list, dict)):\n"
        "        return value\n"
        "    if hasattr(value, 'to_dict'):\n"
        "        return value.to_dict()\n"
        "    return dict(vars(value))\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    slug = component_id[len('comp-'):]\n"
        "    gen_result = _get(inputs, 'generation_result')\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': _get(gen_result, 'spec_bundle_hash'),\n"
        "        'gate_versions': _get(inputs, 'gate_versions'),\n"
        "        'attempts': _get(inputs, 'attempts'),\n"
        "        'provenance_hit': _get(inputs, 'provenance_hit'),\n"
        "        'verification_report': _plain(_get(inputs, 'verification_report')),\n"
        "        'license_scan': _plain(_get(inputs, 'license_scan_result')),\n"
        "        'secret_scan': _plain(_get(inputs, 'secret_scan_result')),\n"
        "    }\n"
        "    text = json.dumps(manifest, indent=2, sort_keys=True, default=str) + '\\n'\n"
        "    for base in ('gen', 'verification'):\n"
        "        target = Path(repo_root) / base / slug / '.provenance.json'\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(text, encoding='utf-8')\n"
        "    _log(['write_provenance', component_id])\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log(['write_sealed_provenance', component_id])\n",
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def files_under(directory):
    found = {}
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            full = Path(root) / name
            rel = full.relative_to(directory).as_posix()
            found[rel] = full.read_bytes()
    return found


def test_cs_zero_edit_001_gen_holds_only_generated_files_and_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_corpus(repo_root)
    build_fakes(repo_root, log_path)

    component_dir = repo_root / "gen" / SLUG
    assert not component_dir.exists()

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    # The pipeline ran generation and wrote the manifest itself.
    calls = [entry[0] for entry in read_log(log_path)]
    assert "run_attempts" in calls
    assert "write_provenance" in calls
    assert calls.index("run_attempts") < calls.index("write_provenance")
    assert "write_sealed_provenance" not in calls

    # Every gate passed, with no human step in between.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "provenance_hit") is False
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is False
    assert field(field(result, "secret_scan"), "flagged") is False
    assert field(result, "contradictions") == []

    # gen/<component>/ holds exactly what generation wrote plus the provenance
    # manifest, byte for byte: nothing added, removed or edited by anyone else.
    present = files_under(component_dir)
    expected_names = set(GENERATED_FILES) | {".provenance.json"}
    assert set(present) == expected_names
    for rel, text in GENERATED_FILES.items():
        assert present[rel] == text.encode("utf-8"), rel

    manifest = json.loads(present[".provenance.json"].decode("utf-8"))
    assert manifest["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert manifest["provenance_hit"] is False