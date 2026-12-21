# hotdocs-criterion: sha256:7db2ffe3ed85e1b743a9f6caed9c47a6a0320695283dee637641ee18215e1464
"""CS-ZERO-EDIT-001: a ratified, non-sealed component's spec change runs
through the pipeline (generation -> verification -> scans -> provenance) and
the resulting gen/<component>/ passes every gate while holding only the files
generation wrote plus the provenance manifest (__pycache__ ignored), with no
hand edit in between."""

import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-widget"
SLUG = "widget"

GENERATED_FILES = {
    "widget.py": "from widget_util import shout\n\n\ndef greet(name):\n    return shout('hello ' + name)\n",
    "widget_util.py": "def shout(text):\n    return text.upper()\n",
}

SPEC_BUNDLE_HASH = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_prelude(log_path):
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
    )


def _build_spec_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / SLUG
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Greets people loudly.\n",
    )
    _write(
        comp_dir / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`greet(name)` MUST return `HELLO <NAME>`.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n\nCovers: R-WIDGET-001\nKind: generated-test\n\n"
        "```gherkin\nGiven a name \"bob\"\nWhen greet is called\nThen it returns \"HELLO BOB\"\n```\n",
    )
    _write(comp_dir / "interface" / "library.md", "# Library\n\n```\ngreet(name: str) -> str\n```\n")
    _write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")


def _build_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    prelude = _log_prelude(log_path)

    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@3.0.0",
        "verifier": "verifier-orchestrator@5.0.0",
        "license_scanner": "license_scanner@4.0.3",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.2.0+v12",
    }
    spec_bundle_parts = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
    assets = [{
        "kind": "python", "path": ".", "definition_sha256": None,
        "adapter_sha256": "sha256:" + "d" * 64, "versions": {"python": "3.13.0"},
        "lockfile_sha256": None,
    }]

    # provenance-checker
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "GATE_VERSIONS = " + repr(gate_versions) + "\n"
        + "SPEC_BUNDLE_PARTS = " + repr(spec_bundle_parts) + "\n"
        + "ASSETS = " + repr(assets) + "\n"
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "\n\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_BUNDLE_HASH\n"
        "        self.spec_bundle_parts = dict(SPEC_BUNDLE_PARTS)\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = [dict(a) for a in ASSETS]\n"
        "        self.drivers = []\n"
        "\n\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    return ProvenanceKey()\n"
        "\n\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    # spec-reviewer
    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions ' + component_id)\n"
        "    return []\n",
    )

    # spec-bundle-assembler
    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prelude
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "SPEC_BUNDLE_PARTS = " + repr(spec_bundle_parts) + "\n"
        + "\n\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble ' + component_id + ' ' + mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': SPEC_BUNDLE_HASH,\n"
        "        'spec': 'greet(name) returns HELLO NAME',\n"
        "        'interface': 'greet(name: str) -> str',\n"
        "        'constraints': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': dict(SPEC_BUNDLE_PARTS),\n"
        "    }\n"
        "\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    # generator: the only writer of the component's code
    _write(
        gen / "generator" / "generator.py",
        prelude
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        + "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "\n\n"
        "def _root(repo_root):\n"
        "    return Path(repo_root) if repo_root is not None else Path.cwd()\n"
        "\n\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    target = _root(repo_root) / 'gen' / component_id[len('comp-'):]\n"
        "    for rel, content in files.items():\n"
        "        path = target / rel\n"
        "        path.parent.mkdir(parents=True, exist_ok=True)\n"
        "        path.write_text(content, encoding='utf-8')\n"
        "        _log('wrote ' + rel)\n"
        "\n\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    component_id = bundle['component_id']\n"
        "    _log('generate ' + component_id)\n"
        "    write_files(component_id, dict(FILES), repo_root=repo_root)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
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
        "\n\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "    return None\n"
        "\n\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', bundle['spec'])]\n"
        "\n\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n",
    )

    # surface-checker
    _write(
        gen / "surface-checker" / "surface_checker.py",
        prelude
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface ' + component_id)\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    # verifier-orchestrator: passes; leaves a __pycache__ as importing would
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prelude
        + "ASSETS = " + repr(assets) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify ' + component_id)\n"
        "    cache = Path(repo_root) / 'gen' / component_id[len('comp-'):] / '__pycache__'\n"
        "    cache.mkdir(parents=True, exist_ok=True)\n"
        "    (cache / 'widget.cpython-313.pyc').write_bytes(b'\\x00\\x01')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 4,\n"
        "        'mutation_killed': 4,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [dict(a) for a in ASSETS],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n",
    )

    # license-scanner
    _write(
        gen / "license-scanner" / "license_scanner.py",
        prelude
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3'\n"
        "\n\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan ' + component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.3',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    # secret-scanner
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False, 'matches': []}\n",
    )

    # provenance-tracker: attempt records live outside gen/
    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record ' + component_id)\n"
        "    return None\n",
    )

    # provenance-writer: writes the manifest into gen/<slug>/ and verification/<slug>/
    _write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n\n"
        "def _get(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name, None)\n"
        "\n\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance ' + component_id)\n"
        "    slug = component_id[len('comp-'):]\n"
        "    gen_result = _get(inputs, 'generation_result')\n"
        "    report = _get(inputs, 'verification_report')\n"
        "    if _get(gen_result, 'files') and report is None:\n"
        "        raise MissingInputError('verification_report')\n"
        "    attempts = _get(inputs, 'attempts')\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': _get(gen_result, 'spec_bundle_hash'),\n"
        "        'spec_bundle_parts': _get(inputs, 'spec_bundle_parts'),\n"
        "        'model_pin': _get(gen_result, 'model'),\n"
        "        'prompt_version': _get(gen_result, 'prompt_version'),\n"
        "        'retry_feedback': _get(gen_result, 'retry_feedback'),\n"
        "        'generation': {'mode': _get(gen_result, 'mode') or 'single',\n"
        "                       'generator_version': 'generator@3.2.0+v12',\n"
        "                       'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "                       'isolation': None},\n"
        "        'attempts': attempts,\n"
        "        'attempt_history': [],\n"
        "        'pipeline_version': 'v1',\n"
        "        'gate_versions': dict(_get(inputs, 'gate_versions') or {}),\n"
        "        'provenance_hit': False,\n"
        "        'generated_at': '2026-12-21T00:00:00Z',\n"
        "        'verification_run_id': slug + '-attempt-' + str(attempts),\n"
        "        'verification_report': report if isinstance(report, dict) else None,\n"
        "        'license_scan': _get(inputs, 'license_scan_result'),\n"
        "        'secret_scan': _get(inputs, 'secret_scan_result'),\n"
        "        'assets': (report or {}).get('assets', []) if isinstance(report, dict) else [],\n"
        "        'drivers': (report or {}).get('drivers', []) if isinstance(report, dict) else [],\n"
        "    }\n"
        "    text = json.dumps(manifest, indent=2, sort_keys=False, default=str)\n"
        "    for top in ('gen', 'verification'):\n"
        "        path = Path(repo_root) / top / slug / '.provenance.json'\n"
        "        path.parent.mkdir(parents=True, exist_ok=True)\n"
        "        path.write_text(text, encoding='utf-8')\n"
        "\n\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance ' + component_id)\n"
        "    raise InvalidSealedInputError('not sealed')\n",
    )


def _component_files(repo_root):
    target = repo_root / "gen" / SLUG
    found = set()
    for path in target.rglob("*"):
        rel = path.relative_to(target)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    _build_spec_corpus(repo_root)
    _build_fakes(repo_root, log_path)

    # Spec merge has happened; gen/<component>/ does not yet exist and no one
    # touches it between here and the pipeline's own result.
    assert not (repo_root / "gen" / SLUG).exists()

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "mock-model", 0, None, None,
    )

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "generate " + COMPONENT_ID in calls
    assert "verify " + COMPONENT_ID in calls
    assert "write_provenance " + COMPONENT_ID in calls

    # Passes every gate.
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "provenance_hit") is False
    assert field(result, "contradictions") == []
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is False
    assert field(field(result, "secret_scan"), "flagged") is False

    # gen/<component>/ holds only what generation wrote plus the manifest,
    # with __pycache__ ignored.
    expected = set(GENERATED_FILES) | {".provenance.json"}
    assert _component_files(repo_root) == expected

    # The generated files are exactly as generation wrote them: untouched.
    for rel, content in GENERATED_FILES.items():
        assert (repo_root / "gen" / SLUG / rel).read_text(encoding="utf-8") == content

    manifest = json.loads((repo_root / "gen" / SLUG / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert manifest["provenance_hit"] is False