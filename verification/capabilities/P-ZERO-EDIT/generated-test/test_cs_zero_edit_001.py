# hotdocs-criterion: sha256:1d7d578141188ff344b09776c2ac68130e98c3dc92c26da270d5ece6c0205177
"""CS-ZERO-EDIT-001 (covers P-ZERO-EDIT).

Given a ratified, non-sealed component spec bundle with complete,
agent-checkable acceptance criteria, when a spec change is merged through
the pipeline (generation -> verification -> scans -> provenance), then the
resulting gen/<component>/ passes every gate and holds only the files
generation wrote plus the provenance manifest (__pycache__ ignored): no
human hand-edit of gen/ is needed to make the merge pass.

The test drives the real `component_gate_runner.run_component_gates` and
the real `generation-loop` (the tool root's copy), with stand-ins under a
fresh `repo_root` for the generator, the model-backed and environment-bound
gates and the provenance writer.
"""

import json
from pathlib import Path

import component_gate_runner


SLUG = "widget"
COMPONENT_ID = "comp-" + SLUG
MODEL = "claude-sonnet-5"

GENERATED_FILES = {
    "widget.py": "from helpers import TWO\n\n\ndef double(n):\n    return n * TWO\n",
    "helpers.py": "TWO = 2\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def log_prelude(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
    )


def build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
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
        "Doubles numbers.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`double(n)` MUST return `n * 2`.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the number 2\n"
        "When double is called with it\n"
        "Then the result is 4\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\ndouble(n: int) -> int\n```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")


def build_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    prelude = log_prelude(log_path)

    # provenance-checker: non-sealed, a miss with no manifest yet.
    write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "class _Obj(dict):\n"
        "    def __getattr__(self, name):\n"
        "        try:\n"
        "            return self[name]\n"
        "        except KeyError:\n"
        "            raise AttributeError(name)\n"
        "\n"
        "GATE_VERSIONS = {\n"
        "    'compiler': 'criterion-compiler@1.0.0',\n"
        "    'generated_test': 'generated_test@3.0.0',\n"
        "    'verifier': 'verifier-orchestrator@5.0.0',\n"
        "    'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "    'secret_scanner': 'secret_scanner@0.0.0',\n"
        "    'generator': 'generator@3.2.0+v12',\n"
        "}\n"
        "PARTS = {'spec': 'sha256:' + '1' * 64, 'dependency_code': 'sha256:' + '2' * 64}\n"
        "HASH = 'sha256:' + 'a' * 64\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker.current_provenance_key')\n"
        "    return _Obj(\n"
        "        spec_bundle_hash=HASH,\n"
        "        spec_bundle_parts=dict(PARTS),\n"
        "        gate_versions=dict(GATE_VERSIONS),\n"
        "        assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                 'adapter_sha256': 'sha256:' + 'b' * 64,\n"
        "                 'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker.check_provenance')\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance_checker.check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    # spec-reviewer: no open contradictions.
    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec_reviewer.open_contradictions')\n"
        "    return []\n",
    )

    # spec-bundle-assembler: a cold bundle.
    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prelude
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec_bundle_assembler.assemble')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
        "        'spec': 'double(n) MUST return n * 2.',\n"
        "        'interface': 'double(n: int) -> int',\n"
        "        'constraints': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:' + '1' * 64,\n"
        "                              'dependency_code': 'sha256:' + '2' * 64},\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('spec_bundle_assembler.assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
        "            'testing': '', 'fixtures': {}}\n",
    )

    # generator: the pipeline's only writer of gen/<component>/ code.
    write(
        gen / "generator" / "generator.py",
        prelude
        + "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "FILES = " + repr(GENERATED_FILES) + "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    base = Path(repo_root) / 'gen' / component_id[len('comp-'):]\n"
        "    for rel, content in files.items():\n"
        "        target = base / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        with open(target, 'w', encoding='utf-8', newline='') as fh:\n"
        "            fh.write(content)\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generator.generate')\n"
        "    if bundle['hint_code'] is None:\n"
        "        write_files(bundle['component_id'], dict(FILES), repo_root)\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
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
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('generator.commit_cache')\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n",
    )

    # surface-checker: the candidate's surface is fine.
    write(
        gen / "surface-checker" / "surface_checker.py",
        prelude
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('surface_checker.check_surface')\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    # verifier-orchestrator: really imports the generated code (which makes
    # Python write a __pycache__ beside it) and checks the criterion.
    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        prelude
        + "import importlib.util\n"
        "import sys\n"
        "import uuid\n"
        "from pathlib import Path\n"
        "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def _load(path, name):\n"
        "    spec = importlib.util.spec_from_file_location(name, path)\n"
        "    module = importlib.util.module_from_spec(spec)\n"
        "    sys.modules[name] = module\n"
        "    spec.loader.exec_module(module)\n"
        "    return module\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier_orchestrator.verify')\n"
        "    slug = component_id[len('comp-'):]\n"
        "    code_dir = Path(repo_root) / 'gen' / slug\n"
        "    ok = False\n"
        "    added = str(code_dir)\n"
        "    sys.path.insert(0, added)\n"
        "    saved_helpers = sys.modules.pop('helpers', None)\n"
        "    name = 'hotdocs_zero_edit_' + uuid.uuid4().hex\n"
        "    try:\n"
        "        module = _load(code_dir / (slug.replace('-', '_') + '.py'), name)\n"
        "        ok = module.double(2) == 4\n"
        "    finally:\n"
        "        sys.modules.pop(name, None)\n"
        "        sys.modules.pop('helpers', None)\n"
        "        if saved_helpers is not None:\n"
        "            sys.modules['helpers'] = saved_helpers\n"
        "        if added in sys.path:\n"
        "            sys.path.remove(added)\n"
        "    result = 'pass' if ok else 'fail'\n"
        "    criterion = {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                 'kind': 'generated-test', 'result': result}\n"
        "    if not ok:\n"
        "        criterion['failure_origin'] = 'implementation'\n"
        "        criterion['failure_detail'] = {'message': 'double(2) != 4',\n"
        "                                       'expected': 4, 'actual': None}\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [criterion],\n"
        "        'requirement_results': {'R-WIDGET-001': result},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 1,\n"
        "        'mutation_killed': 1,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                    'adapter_sha256': 'sha256:' + 'b' * 64,\n"
        "                    'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}],\n"
        "        'drivers': [],\n"
        "        'overall': result,\n"
        "    }\n",
    )

    # provenance-tracker: attempt records live outside gen/.
    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance_tracker.write_attempt_record')\n",
    )

    # license-scanner and secret-scanner: clean.
    write(
        gen / "license-scanner" / "license_scanner.py",
        prelude
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scanner.scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )
    write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scanner.scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False, 'matches': []}\n",
    )

    # provenance-writer: writes the manifest to both locations.
    write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "import json\n"
        "from pathlib import Path\n"
        "\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "def _get(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name, None)\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_provenance')\n"
        "    slug = component_id[len('comp-'):]\n"
        "    gen_result = _get(inputs, 'generation_result')\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': _get(gen_result, 'spec_bundle_hash'),\n"
        "        'model_pin': _get(gen_result, 'model'),\n"
        "        'prompt_version': _get(gen_result, 'prompt_version'),\n"
        "        'attempts': _get(inputs, 'attempts'),\n"
        "        'provenance_hit': _get(inputs, 'provenance_hit'),\n"
        "        'gate_versions': _get(inputs, 'gate_versions'),\n"
        "    }\n"
        "    text = json.dumps(manifest, default=str, sort_keys=True) + '\\n'\n"
        "    for base in (Path(repo_root) / 'gen' / slug, Path(repo_root) / 'verification' / slug):\n"
        "        base.mkdir(parents=True, exist_ok=True)\n"
        "        (base / '.provenance.json').write_text(text, encoding='utf-8')\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance_writer.write_sealed_provenance')\n",
    )


def test_cs_zero_edit_001_gen_holds_only_generated_files_and_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_corpus(repo_root)
    build_fakes(repo_root, log_path)

    gen_dir = repo_root / "gen" / SLUG
    assert not gen_dir.exists(), "gen/<component>/ must start empty: only the pipeline writes it"

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, None
    )

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert "generator.generate" in calls
    assert "verifier_orchestrator.verify" in calls
    assert "license_scanner.scan" in calls
    assert "secret_scanner.scan" in calls
    assert "provenance_writer.write_provenance" in calls

    # Every gate passes.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "contradictions") == []
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True
    attempts = field(result, "attempts")
    assert len(attempts) >= 1
    assert field(attempts[-1], "outcome") == "passed"

    # gen/<component>/ holds only what generation wrote plus the manifest;
    # Python's own __pycache__ is no one's file and is ignored.
    assert gen_dir.is_dir()
    present = set()
    for path in gen_dir.rglob("*"):
        rel = path.relative_to(gen_dir)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            present.add(rel.as_posix())
    assert present == set(GENERATED_FILES) | {".provenance.json"}

    # The generated files are byte-for-byte what generation wrote: nothing
    # was hand-edited between generation and the pipeline's merge.
    for rel, content in GENERATED_FILES.items():
        with open(gen_dir / rel, "r", encoding="utf-8", newline="") as fh:
            assert fh.read() == content

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)