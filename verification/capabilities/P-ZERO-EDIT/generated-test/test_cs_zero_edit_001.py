# hotdocs-criterion: sha256:b1e167261d2fb6203dcd2a152e2ec86a6d0ec186002662025da4c745c5986473
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline leaves
gen/<component>/ holding only the files generation wrote plus the
provenance manifest, having passed every gate, with no hand edit.

The pipeline is driven through component-gate-runner's
run_component_gates; the real generation-loop (the tool root's copy)
runs the attempt, and every dependency below it is a fake written under
a fresh repo_root in flat-module shape, matching its documented
signature and return shape.
"""

import json
from pathlib import Path

import component_gate_runner


SLUG = "widget"
COMPONENT_ID = "comp-widget"
MODEL = "claude-sonnet-5"
SPEC_BUNDLE_HASH = "sha256:" + "a" * 64

GENERATED_FILES = {
    "widget.py": "from widget_util import greet\n\n\ndef hello():\n    return greet('hi')\n",
    "widget_util.py": "def greet(text):\n    return text\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def header(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "\n"
    )


def write_fake(repo_root, slug, source):
    module = slug.replace("-", "_")
    write(repo_root / "gen" / slug / (module + ".py"), source)


def build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Says hello.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`hello()` MUST return `\"hi\"`.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the widget module\n"
        "When hello is called\n"
        "Then it returns \"hi\"\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nhello() -> str\n```\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")


def build_fakes(repo_root, log_path):
    h = header(log_path)

    write_fake(
        repo_root,
        "provenance-checker",
        h
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_BUNDLE_HASH) + "\n"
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
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    write_fake(
        repo_root,
        "spec-reviewer",
        h
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions ' + component_id)\n"
        "    return []\n",
    )

    write_fake(
        repo_root,
        "spec-bundle-assembler",
        h
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble ' + component_id + ' ' + mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        "        'spec': 'Widget says hello.',\n"
        "        'interface': 'hello() -> str',\n"
        "        'constraints': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "    }\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion ' + criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    write_fake(
        repo_root,
        "generator",
        h
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "\n"
        "\n"
        "def _get(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
        "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate ' + _get(bundle, 'component_id'))\n"
        "    out = Path(repo_root) / 'gen' / 'widget'\n"
        "    out.mkdir(parents=True, exist_ok=True)\n"
        "    for name, text in FILES.items():\n"
        "        (out / name).write_text(text, encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': _get(bundle, 'component_id'),\n"
        "        'spec_bundle_hash': _get(bundle, 'spec_bundle_hash'),\n"
        "        'model': model,\n"
        "        'prompt_version': PROMPT_VERSION,\n"
        "        'cache_hit': False,\n"
        "        'files': dict(FILES),\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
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
        "    return None\n"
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
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n",
    )

    write_fake(
        repo_root,
        "surface-checker",
        h
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface ' + component_id)\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    write_fake(
        repo_root,
        "verifier-orchestrator",
        h
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify ' + component_id)\n"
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
        "        'mutation_mutants': 4,\n"
        "        'mutation_killed': 4,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                    'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                    'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n",
    )

    write_fake(
        repo_root,
        "provenance-tracker",
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record ' + component_id)\n"
        "    return None\n",
    )

    write_fake(
        repo_root,
        "license-scanner",
        h
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3'\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan ' + component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.3',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    write_fake(
        repo_root,
        "secret-scanner",
        h
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False, 'matches': []}\n",
    )

    write_fake(
        repo_root,
        "provenance-writer",
        h
        + "import hashlib\n"
        "\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def _get(value, name, default=None):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name, default)\n"
        "    return getattr(value, name, default)\n"
        "\n"
        "\n"
        "def _plain(value):\n"
        "    if value is None or isinstance(value, (dict, list, str, int, float, bool)):\n"
        "        return value\n"
        "    if hasattr(value, 'to_dict'):\n"
        "        return value.to_dict()\n"
        "    return dict(vars(value))\n"
        "\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    root = Path(repo_root)\n"
        "    out = {}\n"
        "    for base in (root / 'gen' / slug, root / 'verification' / slug / 'generated-test'):\n"
        "        if not base.is_dir():\n"
        "            continue\n"
        "        for p in sorted(base.rglob('*')):\n"
        "            rel = p.relative_to(root)\n"
        "            if not p.is_file() or '__pycache__' in rel.parts or p.name == '.provenance.json':\n"
        "                continue\n"
        "            out[rel.as_posix()] = 'sha256:' + hashlib.sha256(p.read_bytes()).hexdigest()\n"
        "    return out\n"
        "\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance ' + component_id)\n"
        "    slug = component_id[len('comp-'):]\n"
        "    gen_result = _plain(_get(inputs, 'generation_result'))\n"
        "    report = _plain(_get(inputs, 'verification_report'))\n"
        "    if gen_result.get('files') and report is None:\n"
        "        raise MissingInputError('verification_report')\n"
        "    attempts = _get(inputs, 'attempts')\n"
        "    history = []\n"
        "    for entry in _get(inputs, 'attempt_history', []) or []:\n"
        "        history.append({k: _get(entry, k) for k in ('number', 'outcome', 'retry_feedback',\n"
        "                        'error_category', 'failed_requirements', 'transcript_sha256')})\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': gen_result.get('spec_bundle_hash'),\n"
        "        'spec_bundle_parts': _get(inputs, 'spec_bundle_parts'),\n"
        "        'model_pin': gen_result.get('model'),\n"
        "        'prompt_version': gen_result.get('prompt_version'),\n"
        "        'retry_feedback': gen_result.get('retry_feedback'),\n"
        "        'generation': {'mode': gen_result.get('mode') or 'single',\n"
        "                       'generator_version': 'generator@3.2.0+v12',\n"
        "                       'transcript_sha256': gen_result.get('transcript_sha256'),\n"
        "                       'turns': gen_result.get('turns'),\n"
        "                       'tool_calls': gen_result.get('tool_calls'),\n"
        "                       'isolation': gen_result.get('isolation')},\n"
        "        'attempts': attempts,\n"
        "        'attempt_history': history,\n"
        "        'pipeline_version': 'v1',\n"
        "        'gate_versions': dict(_get(inputs, 'gate_versions') or {}),\n"
        "        'provenance_hit': bool(_get(inputs, 'provenance_hit')),\n"
        "        'generated_at': '2026-01-01T00:00:00Z',\n"
        "        'verification_run_id': slug + '-attempt-' + str(attempts),\n"
        "        'verification_report': report,\n"
        "        'license_scan': _plain(_get(inputs, 'license_scan_result')),\n"
        "        'secret_scan': _plain(_get(inputs, 'secret_scan_result')),\n"
        "        'assets': (report or {}).get('assets', []),\n"
        "        'drivers': (report or {}).get('drivers', []),\n"
        "        'code_files': code_files(component_id, repo_root),\n"
        "    }\n"
        "    text = json.dumps(manifest, indent=2, default=str) + '\\n'\n"
        "    for base in (Path(repo_root) / 'gen' / slug, Path(repo_root) / 'verification' / slug):\n"
        "        base.mkdir(parents=True, exist_ok=True)\n"
        "        (base / '.provenance.json').write_text(text, encoding='utf-8')\n"
        "\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance ' + component_id)\n"
        "    raise InvalidSealedInputError('not sealed')\n",
    )


def files_under(directory):
    out = set()
    for p in directory.rglob("*"):
        rel = p.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out.add(rel.as_posix())
    return out


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    build_corpus(repo_root)
    build_fakes(repo_root, log_path)

    gen_dir = repo_root / "gen" / SLUG
    assert not gen_dir.exists()

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, seed=0
    )

    calls = log_path.read_text(encoding="utf-8").splitlines()

    # The pipeline itself ran end to end: generation, verification, scans,
    # provenance — nothing in between was done by hand.
    assert ("generate " + COMPONENT_ID) in calls
    assert calls.count("generate " + COMPONENT_ID) == 1
    assert ("verify " + COMPONENT_ID) in calls
    assert ("license_scan " + COMPONENT_ID) in calls
    assert "secret_scan" in calls
    assert ("write_provenance " + COMPONENT_ID) in calls

    # Every gate passed.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "contradictions") == []
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is False
    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "passed"

    # gen/<component>/ holds exactly what generation wrote plus the
    # provenance manifest; a __pycache__ directory is ignored.
    assert gen_dir.is_dir()
    assert files_under(gen_dir) == set(GENERATED_FILES) | {".provenance.json"}

    # Each generated file is byte-for-byte what generation wrote: no edit.
    for name, text in GENERATED_FILES.items():
        assert (gen_dir / name).read_text(encoding="utf-8") == text

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert manifest["provenance_hit"] is False