# hotdocs-criterion: sha256:fbc09ee74970437b63ab36da155ddd8d4b143ed3e1eef06532f244eaa750d764
"""CS-ZERO-EDIT-001: a ratified, non-sealed component's spec change goes
through the pipeline alone, and the resulting gen/<component>/ passes every
gate while holding only the files generation wrote plus the provenance
manifest (a __pycache__ directory is ignored). No human touches gen/.

The pipeline's own orchestration (component-gate-runner, generation-loop,
provenance-writer) is the real code from the tool root; the dependencies
that would need a model, a network or a full corpus are faked as flat
modules under a fresh temporary repo_root.
"""

import json
from pathlib import Path

import agentic_generator
import cache_manager
import capability_scenario_verifier
import component_gate_runner
import criterion_compiler
import driver_browser
import generation_loop
import generator
import graph_query_engine
import hotdocs_cli
import hotdocs_init
import impact_analyzer
import kind_container_policy
import kind_css
import kind_data_schema
import kind_javascript
import kind_python
import kind_sql
import llm_endpoint
import llm_tool_endpoint
import mutation_scorer
import provenance_checker
import provenance_writer
import review_packet_builder
import run_environment
import spec_bundle_assembler
import surface_checker
import test_author
import test_probe
import test_supply
import verifier_orchestrator


COMPONENT_ID = "comp-widget"
SLUG = "widget"
SPEC_BUNDLE_HASH = "sha256:" + "ab" * 32
GENERATED_FILES = {
    "widget.py": "def greet(name):\n    return 'hello ' + name\n",
    "widget_helpers.py": "PREFIX = 'hello '\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    """A ratified, non-sealed component spec with a complete criterion."""
    comp = repo_root / "specs" / "components" / SLUG
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-ZERO-EDIT]\n"
        "---\n\n"
        "# Widget\n\n"
        "## Purpose\n\n"
        "Greets a name.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`greet(name)` MUST return `hello ` followed by the name.\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the name \"ada\"\n"
        "When greet is called with it\n"
        "Then the result is \"hello ada\"\n"
        "```\n",
    )
    _write(comp / "interface" / "library.md", "# Library\n\n```\ngreet(name: str) -> str\n```\n")
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    _write(
        repo_root / "specs" / "product" / "P-ZERO-EDIT.md",
        "---\n"
        "id: P-ZERO-EDIT\n"
        "title: Zero-Human-Edit Merge\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n\n"
        "# Zero-Human-Edit Merge\n",
    )


def _python_asset():
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "cd" * 32,
        "versions": {"python": "3.14.6"},
        "lockfile_sha256": None,
    }


def _gate_versions():
    return {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@3.0.0",
        "verifier": "verifier-orchestrator@4.0.0",
        "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.2.0+v12",
    }


def _header(log_dir):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG_DIR = Path(" + repr(str(log_dir)) + ")\n"
        "def _log(name, line):\n"
        "    LOG_DIR.mkdir(parents=True, exist_ok=True)\n"
        "    with open(LOG_DIR / (name + '.log'), 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
    )


def _write_fakes(repo_root, log_dir):
    gen = repo_root / "gen"
    header = _header(log_dir)

    # provenance-checker: not sealed; a miss with no manifest.
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        header
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "GATE_VERSIONS = " + repr(_gate_versions()) + "\n"
        + "ASSETS = " + repr([_python_asset()]) + "\n"
        + "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_BUNDLE_HASH\n"
        "        self.spec_bundle_parts = {'spec': SPEC_BUNDLE_HASH, 'dependency_code': SPEC_BUNDLE_HASH}\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = [dict(a) for a in ASSETS]\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance_checker', 'current_sealed_key ' + component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance_checker', 'current_provenance_key ' + component_id)\n"
        "    return ProvenanceKey()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance_checker', 'check_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    # spec-bundle-assembler: a cold bundle.
    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        header
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec_bundle_assembler', 'assemble ' + component_id + ' ' + mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_BUNDLE_HASH,\n"
        "            'spec': 'greet(name) returns hello name', 'interface': 'greet(name: str) -> str',\n"
        "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},\n"
        "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': SPEC_BUNDLE_HASH, 'dependency_code': SPEC_BUNDLE_HASH}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    # generator: the stand-in model's output, written into gen/<slug>/ in cold mode.
    _write(
        gen / "generator" / "generator.py",
        header
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        + "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generator', 'generate ' + bundle['component_id'])\n"
        "    slug = bundle['component_id'][len('comp-'):]\n"
        "    if bundle['hint_code'] is None:\n"
        "        out = Path(repo_root) / 'gen' / slug\n"
        "        out.mkdir(parents=True, exist_ok=True)\n"
        "        for rel, text in FILES.items():\n"
        "            target = out / rel\n"
        "            target.parent.mkdir(parents=True, exist_ok=True)\n"
        "            with open(target, 'w', encoding='utf-8', newline='') as fh:\n"
        "                fh.write(text)\n"
        "    return {'component_id': bundle['component_id'], 'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
        "            'model': model, 'prompt_version': PROMPT_VERSION, 'cache_hit': False,\n"
        "            'files': dict(FILES), 'model_call_error': None, 'refused': None,\n"
        "            'retry_feedback': retry_feedback, 'mode': 'single', 'transcript_sha256': None,\n"
        "            'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('generator', 'commit_cache')\n"
        "    return None\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n",
    )

    # surface-checker: the candidate's surface is fine.
    _write(
        gen / "surface-checker" / "surface_checker.py",
        header
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('surface_checker', 'check_surface ' + component_id)\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    # verifier-orchestrator: passes only on the exact code generation wrote.
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        header
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        + "ASSETS = " + repr([_python_asset()]) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier_orchestrator', 'verify ' + component_id)\n"
        "    slug = component_id[len('comp-'):]\n"
        "    code_dir = Path(repo_root) / 'gen' / slug\n"
        "    ok = all((code_dir / rel).is_file() and\n"
        "             (code_dir / rel).read_text(encoding='utf-8') == text\n"
        "             for rel, text in FILES.items())\n"
        "    result = 'pass' if ok else 'fail'\n"
        "    criterion = {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                 'kind': 'generated-test', 'result': result}\n"
        "    if not ok:\n"
        "        criterion['failure_origin'] = 'implementation'\n"
        "        criterion['failure_detail'] = {'message': 'generated code differs', 'expected': None, 'actual': None}\n"
        "    return {'component_id': component_id, 'criteria': [criterion],\n"
        "            'requirement_results': {'R-WIDGET-001': result}, 'interface_drift': False,\n"
        "            'mutation_score': 1.0 if ok else None, 'mutation_error': None,\n"
        "            'assets': [dict(a) for a in ASSETS], 'drivers': [], 'overall': result}\n",
    )

    # provenance-tracker: attempt records live under .hotdocs/, never under gen/.
    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        header
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance_tracker', 'write_attempt_record ' + component_id)\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    n = len([p for p in d.iterdir() if p.is_file()]) + 1\n"
        "    (d / ('attempt-' + str(n) + '.json')).write_text(\n"
        "        json.dumps({'spec_bundle_hash': spec_bundle_hash}), encoding='utf-8')\n",
    )

    # license-scanner and secret-scanner: clean.
    _write(
        gen / "license-scanner" / "license_scanner.py",
        header
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scanner', 'scan ' + component_id)\n"
        "    return {'component_id': component_id, 'gate_version': gate_version(repo_root),\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        header
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def scan(repo_root):\n"
        "    _log('secret_scanner', 'scan')\n"
        "    return {'scope': 'repo', 'gate_version': gate_version(repo_root),\n"
        "            'flagged': False, 'matches': []}\n",
    )


def _log_lines(log_dir, name):
    path = log_dir / (name + ".log")
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _files_under(directory):
    out = []
    for p in directory.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        out.append(rel.as_posix())
    return sorted(out)


def test_cs_zero_edit_001_pipeline_alone_produces_a_passing_gen_dir(tmp_path):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    repo_root.mkdir()
    _build_corpus(repo_root)
    _write_fakes(repo_root, log_dir)

    gen_dir = repo_root / "gen" / SLUG
    assert not gen_dir.exists(), "fixture must start with no gen/<component>/"

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "claude-sonnet-5", 0, None,
    )

    # The pipeline itself ran generation and verification, once each, with no
    # one editing gen/ in between.
    assert len(_log_lines(log_dir, "generator")) >= 1
    assert any(l.startswith("generate ") for l in _log_lines(log_dir, "generator"))
    assert any(l.startswith("verify ") for l in _log_lines(log_dir, "verifier_orchestrator"))

    # Every gate passes.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    verification = field(result, "verification")
    assert verification is not None
    assert field(verification, "overall") == "pass"
    for criterion in field(verification, "criteria"):
        assert field(criterion, "result") == "pass"
    license_scan = field(result, "license_scan")
    assert field(license_scan, "blocked") is not True
    secret_scan = field(result, "secret_scan")
    assert field(secret_scan, "flagged") is not True
    attempts = field(result, "attempts")
    assert attempts, "the pipeline must record its attempts"
    assert field(attempts[-1], "outcome") == "passed"

    # gen/<component>/ holds only what generation wrote plus the provenance
    # manifest; __pycache__ is no one's file and is ignored.
    assert gen_dir.is_dir()
    expected = sorted(set(GENERATED_FILES) | {".provenance.json"})
    assert _files_under(gen_dir) == expected

    # Each generated file is byte-for-byte what generation wrote: untouched.
    for rel, text in GENERATED_FILES.items():
        with open(gen_dir / rel, "r", encoding="utf-8", newline="") as fh:
            assert fh.read() == text

    # The manifest is the pipeline's own record of this landing.
    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"] is not None
    assert manifest["verification_report"]["overall"] == "pass"