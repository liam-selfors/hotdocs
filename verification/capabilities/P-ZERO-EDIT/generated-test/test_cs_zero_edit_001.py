# hotdocs-criterion: sha256:18ecab91a3660ecbb34125c21dfec3a8af5db240a82840395890d4665a126e1a
"""CS-ZERO-EDIT-001: a non-sealed component's spec change goes through the
pipeline (assemble -> generation -> surface check -> verification -> scans ->
provenance) and the resulting gen/<component>/ passes every gate while holding
only the files generation wrote plus the provenance manifest, with no hand
edit in between.

The pipeline entry point is component-gate-runner's `run_component_gates`.
Its dependencies are faked in flat-module shape under a fresh repo_root's
gen/<dependency-slug>/<module>.py; generation-loop is the real one, loaded
from the tool root, since no fake is written for it.
"""

import json
from pathlib import Path

import component_gate_runner


SLUG = "widget"
COMPONENT_ID = "comp-widget"
MODEL = "claude-sonnet-5"
BUNDLE_HASH = "sha256:" + "a" * 64
FILES = {
    "widget.py": "def hello():\n    return 'hi'\n",
    "helpers/text.py": "def shout(s):\n    return s.upper()\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _header(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def _slug(component_id):\n"
        "    return component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "\n"
        "\n"
        "def _plain(value):\n"
        "    if value is None or isinstance(value, (str, int, float, bool)):\n"
        "        return value\n"
        "    if isinstance(value, dict):\n"
        "        return {str(k): _plain(v) for k, v in value.items()}\n"
        "    if isinstance(value, (list, tuple)):\n"
        "        return [_plain(v) for v in value]\n"
        "    if hasattr(value, 'to_dict'):\n"
        "        return _plain(value.to_dict())\n"
        "    if hasattr(value, '__dict__'):\n"
        "        return _plain(vars(value))\n"
        "    return str(value)\n"
        "\n"
    )


def _fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    _write(repo_root / "gen" / slug / (module + ".py"), source)


def _build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "owners: [pipeline-team]\n"
        "last_ratified_commit: 0000000\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Greets callers.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`hello()` MUST return the string `hi`.\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the widget module\n"
        "When hello is called\n"
        "Then it returns hi\n"
        "```\n",
    )
    _write(comp / "interface" / "library.md", "# Library\n\n```\nhello() -> str\n```\n")
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    # The criterion's committed generated test already exists, so nothing is
    # stale and nothing is removed.
    _write(
        repo_root / "verification" / SLUG / "generated-test" / "test_ac_widget_001.py",
        "def test_placeholder():\n    assert True\n",
    )


def _build_fakes(repo_root, log_path):
    h = _header(log_path)

    _fake(repo_root, "provenance-checker", h + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(BUNDLE_HASH) + "\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@3.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.2.0+v12',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _fake(repo_root, "spec-reviewer", h + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n"
    ))

    _fake(repo_root, "spec-bundle-assembler", h + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble ' + mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': " + repr(BUNDLE_HASH) + ",\n"
        "        'spec': 'Widget greets callers.',\n"
        "        'interface': 'hello() -> str',\n"
        "        'constraints': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None if mode == 'cold' else {},\n"
        "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "    }\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _fake(repo_root, "generator", h + (
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "FILES = " + repr(FILES) + "\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    base = Path(repo_root) / 'gen' / _slug(component_id)\n"
        "    for rel, content in files.items():\n"
        "        target = base / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_bytes(content.encode('utf-8'))\n"
        "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate')\n"
        "    files = dict(FILES)\n"
        "    if bundle['hint_code'] is None:\n"
        "        write_files(bundle['component_id'], files, repo_root)\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
        "        'model': model,\n"
        "        'prompt_version': PROMPT_VERSION,\n"
        "        'cache_hit': False,\n"
        "        'files': files,\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': list(retry_feedback) if retry_feedback else None,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    ))

    _fake(repo_root, "surface-checker", h + (
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface')\n"
        "    return {'ok': True, 'findings': []}\n"
    ))

    _fake(repo_root, "verifier-orchestrator", h + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 2,\n"
        "        'mutation_killed': 2,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                    'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                    'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
    ))

    _fake(repo_root, "provenance-tracker", h + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
    ))

    _fake(repo_root, "license-scanner", h + (
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3'\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.3',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n"
    ))

    _fake(repo_root, "secret-scanner", h + (
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False, 'matches': []}\n"
    ))

    _fake(repo_root, "provenance-writer", h + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance')\n"
        "    data = _plain(inputs)\n"
        "    text = json.dumps(data, indent=2, sort_keys=True, default=str) + '\\n'\n"
        "    for top in ('gen', 'verification'):\n"
        "        target = Path(repo_root) / top / _slug(component_id) / '.provenance.json'\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(text, encoding='utf-8')\n"
        "\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance')\n"
    ))


def _gen_files(base):
    found = set()
    for path in base.rglob("*"):
        rel = path.relative_to(base)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_alone_produces_passing_gen(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_corpus(repo_root)
    _build_fakes(repo_root, log_path)

    gen_dir = repo_root / "gen" / SLUG
    assert not gen_dir.exists()

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, None
    )

    # --- every gate passed -------------------------------------------------
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "contradictions") == []
    assert field(result, "removed_tests") == []

    verification = field(result, "verification")
    assert verification is not None
    assert field(verification, "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is False
    assert field(field(result, "secret_scan"), "flagged") is False

    attempts = field(result, "attempts")
    assert len(attempts) >= 1
    assert field(attempts[-1], "outcome") == "passed"

    calls = log_path.read_text(encoding="utf-8").splitlines()
    for step in ("assemble cold", "generate", "check_surface", "verify",
                 "license_scan", "secret_scan", "write_provenance"):
        assert step in calls, (step, calls)
    assert calls.index("assemble cold") < calls.index("generate")
    assert calls.index("generate") < calls.index("check_surface")
    assert calls.index("check_surface") < calls.index("verify")
    assert calls.index("verify") < calls.index("write_provenance")
    assert "write_sealed_provenance" not in calls

    # --- gen/<component>/ holds only generation's files + the manifest ------
    assert gen_dir.is_dir()
    assert _gen_files(gen_dir) == set(FILES) | {".provenance.json"}

    # Every generated file is byte-for-byte what generation wrote: no edit.
    for rel, content in FILES.items():
        assert (gen_dir / rel).read_bytes() == content.encode("utf-8"), rel

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)