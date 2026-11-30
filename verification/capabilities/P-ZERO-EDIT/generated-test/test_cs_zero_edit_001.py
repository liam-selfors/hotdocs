# hotdocs-criterion: sha256:bee4c98474deeda112a8c52f62798e000df0ef2415a86cc9b195b29f500e9b78
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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
import kind_css
import kind_javascript
import kind_python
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
MODULE = "widget"
GENERATED_SOURCE = "def double(n):\n    return n * 2\n"
HUMAN_NAME = "Human Developer"
HUMAN_EMAIL = "human@example.invalid"
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@example.invalid"
SPEC_HASH = "sha256:" + "ab" * 32


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(repo_root, *args, author=None):
    env = dict(os.environ)
    if author is not None:
        name, email = author
        env["GIT_AUTHOR_NAME"] = name
        env["GIT_AUTHOR_EMAIL"] = email
        env["GIT_COMMITTER_NAME"] = name
        env["GIT_COMMITTER_EMAIL"] = email
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["HOME"] = str(repo_root.parent)
    completed = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"] + list(args),
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    return completed.stdout


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def logger_source(log_path):
    return (
        "import json\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(json.dumps(entry) + '\\n')\n"
    )


def build_spec(repo_root):
    base = repo_root / "specs" / "components" / SLUG
    write(
        base / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# Widget\n\n"
        "## Purpose\n\n"
        "Doubles integers.\n",
    )
    write(
        base / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`double(n)` MUST return twice `n`.\n",
    )
    write(
        base / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the integer 21\n"
        "When double is called with it\n"
        "Then the result is 42\n"
        "```\n",
    )
    write(base / "interface" / "library.md", "# Library\n\n```\ndouble(n: int) -> int\n```\n")
    write(base / "constraints.md", "# Constraints\n\nPure function.\n")


def build_fakes(repo_root, log_path):
    log = logger_source(log_path)
    gen = repo_root / "gen"

    write(
        gen / "provenance-checker" / "provenance_checker.py",
        log
        + "from types import SimpleNamespace\n"
        "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "GATE_VERSIONS = {\n"
        "    'compiler': 'criterion-compiler@1.0.0',\n"
        "    'generated_test': 'generated_test@3.0.0',\n"
        "    'verifier': 'verifier-orchestrator@4.0.0',\n"
        "    'license_scanner': 'license_scanner@4.0.3+fake',\n"
        "    'secret_scanner': 'secret_scanner@0.0.0',\n"
        "    'generator': 'generator@3.2.0+v12',\n"
        "}\n"
        "PARTS = {'spec': SPEC_HASH, 'dependency_code': SPEC_HASH}\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        "    return SimpleNamespace(spec_bundle_hash=SPEC_HASH, spec_bundle_parts=dict(PARTS),\n"
        "                           gate_versions=dict(GATE_VERSIONS),\n"
        "                           assets=[{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                                    'adapter_sha256': 'sha256:00', 'versions': {}, 'lockfile_sha256': None}],\n"
        "                           drivers=[])\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        log
        + "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_HASH,\n"
        "            'spec': 'double(n) MUST return twice n', 'interface': 'double(n: int) -> int',\n"
        "            'constraints': 'Pure function.', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None,\n"
        "            'spec_bundle_parts': {'spec': SPEC_HASH, 'dependency_code': SPEC_HASH}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-WIDGET-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n",
    )

    write(
        gen / "generator" / "generator.py",
        log
        + "from pathlib import Path\n"
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "GENERATED = " + repr(GENERATED_SOURCE) + "\n"
        "def _slug(component_id):\n"
        "    return component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    target = Path(repo_root) / 'gen' / _slug(component_id)\n"
        "    for rel, content in files.items():\n"
        "        path = target / rel\n"
        "        path.parent.mkdir(parents=True, exist_ok=True)\n"
        "        path.write_text(content, encoding='utf-8')\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    component_id = bundle['component_id']\n"
        "    files = {_slug(component_id).replace('-', '_') + '.py': GENERATED}\n"
        "    if bundle['hint_code'] is None:\n"
        "        write_files(component_id, files, repo_root=repo_root)\n"
        "    _log({'call': 'generate', 'component_id': component_id, 'files': files})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
        "            'model': model, 'prompt_version': PROMPT_VERSION, 'cache_hit': False,\n"
        "            'files': files, 'model_call_error': None, 'refused': None,\n"
        "            'retry_feedback': retry_feedback, 'mode': 'single', 'transcript_sha256': None,\n"
        "            'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache'})\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', bundle['spec'])]\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n",
    )

    write(
        gen / "surface-checker" / "surface_checker.py",
        log
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'call': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        log
        + "import importlib.util\n"
        "import sys\n"
        "from pathlib import Path\n"
        "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    slug = component_id[len('comp-'):]\n"
        "    module_name = slug.replace('-', '_')\n"
        "    path = Path(repo_root) / 'gen' / slug / (module_name + '.py')\n"
        "    result = 'fail'\n"
        "    if path.is_file():\n"
        "        unique = 'hotdocs_verify_' + module_name\n"
        "        spec = importlib.util.spec_from_file_location(unique, path)\n"
        "        module = importlib.util.module_from_spec(spec)\n"
        "        sys.modules[unique] = module\n"
        "        try:\n"
        "            spec.loader.exec_module(module)\n"
        "            if module.double(21) == 42 and module.double(-3) == -6:\n"
        "                result = 'pass'\n"
        "        finally:\n"
        "            sys.modules.pop(unique, None)\n"
        "    _log({'call': 'verify', 'component_id': component_id, 'result': result})\n"
        "    criterion = {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001', 'kind': 'generated-test',\n"
        "                 'result': result}\n"
        "    if result == 'fail':\n"
        "        criterion['failure_origin'] = 'implementation'\n"
        "        criterion['failure_detail'] = {'message': 'double failed', 'expected': 42, 'actual': None}\n"
        "    return {'component_id': component_id, 'criteria': [criterion],\n"
        "            'requirement_results': {'R-WIDGET-001': result}, 'interface_drift': False,\n"
        "            'mutation_score': 1.0, 'mutation_error': None,\n"
        "            'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:00', 'versions': {}, 'lockfile_sha256': None}],\n"
        "            'drivers': [], 'overall': result}\n",
    )

    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        log
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n",
    )

    write(
        gen / "license-scanner" / "license_scanner.py",
        log
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+fake'\n"
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.3+fake',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    write(
        gen / "secret-scanner" / "secret_scanner.py",
        log
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0', 'flagged': False, 'matches': []}\n",
    )

    write(
        gen / "provenance-writer" / "provenance_writer.py",
        log
        + "import json\n"
        "from pathlib import Path\n"
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def _plain(value):\n"
        "    if hasattr(value, 'to_dict'):\n"
        "        return value.to_dict()\n"
        "    return value\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    slug = component_id[len('comp-'):]\n"
        "    manifest = {'spec_bundle_hash': _plain(inputs['generation_result'])['spec_bundle_hash']\n"
        "                    if isinstance(_plain(inputs['generation_result']), dict) else None,\n"
        "                'verification_overall': _plain(inputs['verification_report'])['overall']\n"
        "                    if isinstance(_plain(inputs['verification_report']), dict) else None,\n"
        "                'provenance_hit': inputs['provenance_hit'], 'attempts': inputs['attempts']}\n"
        "    for base in (Path(repo_root) / 'gen' / slug, Path(repo_root) / 'verification' / slug):\n"
        "        base.mkdir(parents=True, exist_ok=True)\n"
        "        (base / '.provenance.json').write_text(json.dumps(manifest, sort_keys=True), encoding='utf-8')\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id})\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    raise InvalidSealedInputError('not sealed')\n",
    )


def test_spec_change_merges_through_pipeline_with_zero_human_edits_to_gen(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is required to observe commit authorship")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    human = (HUMAN_NAME, HUMAN_EMAIL)
    pipeline = (PIPELINE_NAME, PIPELINE_EMAIL)

    git(repo_root, "init", "-q")
    write(repo_root / ".gitignore", ".hotdocs/\n__pycache__/\n")

    # Tooling stand-ins are present before the spec change.
    build_fakes(repo_root, log_path)
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "tooling", author=human)

    # The ratified spec change, merged by a human.
    build_spec(repo_root)
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "spec: add widget", author=human)
    spec_merge = git(repo_root, "rev-parse", "HEAD").strip()

    assert not (repo_root / "gen" / SLUG).exists()

    # The pipeline alone runs: generation -> verification -> scans -> provenance.
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "claude-sonnet-5", seed=0, llm_backend=None
    )

    # Every gate passes.
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "provenance_hit") is False
    verification = field(result, "verification")
    assert field(verification, "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is False
    assert field(field(result, "secret_scan"), "flagged") is False
    attempts = field(result, "attempts")
    assert len(attempts) >= 1
    assert field(attempts[-1], "outcome") == "passed"

    calls = [entry["call"] for entry in read_log(log_path)]
    assert "generate" in calls
    assert "verify" in calls
    assert "license_scan" in calls
    assert "secret_scan" in calls
    assert "write_provenance" in calls

    # gen/<component>/ holds exactly what the pipeline's generator produced.
    generated = [entry for entry in read_log(log_path) if entry["call"] == "generate"][-1]["files"]
    gen_dir = repo_root / "gen" / SLUG
    for rel, content in generated.items():
        assert (gen_dir / rel).read_text(encoding="utf-8") == content
    assert (gen_dir / ".provenance.json").is_file()

    # Nothing outside the pipeline's own output was touched since the spec merge.
    status = git(repo_root, "status", "--porcelain", "--untracked-files=all")
    changed = [line[3:] for line in status.splitlines() if line.strip()]
    assert changed, "the pipeline produced no output"
    for path in changed:
        assert path.startswith("gen/" + SLUG + "/") or path.startswith("verification/" + SLUG + "/"), path

    # The pipeline's own merge commit.
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "pipeline: generate comp-widget", author=pipeline)
    pipeline_merge = git(repo_root, "rev-parse", "HEAD").strip()

    authors = git(
        repo_root, "log", "--format=%an <%ae>", spec_merge + ".." + pipeline_merge, "--", "gen/" + SLUG + "/"
    ).split("\n")
    authors = [a for a in authors if a.strip()]
    assert authors, "no commit touched gen/<component>/"
    human_commits = [a for a in authors if a != PIPELINE_NAME + " <" + PIPELINE_EMAIL + ">"]
    assert human_commits == []

    # The merged gen/<component>/ is the pipeline's output, byte for byte.
    for rel, content in generated.items():
        committed = git(repo_root, "show", pipeline_merge + ":gen/" + SLUG + "/" + rel)
        assert committed == content