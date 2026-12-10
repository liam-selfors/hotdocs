# hotdocs-criterion: sha256:a3b2c3664f60ee22911c628e19f4efab04da032c164437e4d2bdfb4afc387c2a
"""CS-ZERO-EDIT-001: a ratified, non-sealed component's spec change merges
through the pipeline with zero human edits to gen/<component>/.

The pipeline is driven through component_gate_runner.run_component_gates,
the one entry `hotdocs generate` uses. Every dependency it loads is a
stand-in written under a fresh repo_root's gen/<slug>/<module>.py. The
generation stand-in writes the component's files exactly as a generator
would, and Python's own __pycache__ appears beside them. No test code
touches gen/widget/ between the spec merge commit and the pipeline's merge
commit. The test then checks that:

- every gate passes;
- every commit touching gen/widget/ after the spec merge is authored by
  the pipeline;
- gen/widget/ holds exactly the generated files and .provenance.json,
  ignoring __pycache__.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import component_gate_runner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODEL = "claude-sonnet-5"
SPEC_HASH = "sha256:" + "ab" * 32

GENERATED_FILES = {
    "widget.py": "def make_widget(name):\n    return {'name': name}\n",
}

PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@hotdocs.invalid"
HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec-author@hotdocs.invalid"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def log_prelude(log_path):
    return (
        "import json\n"
        "import os\n"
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


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "components" / SLUG / "component.md",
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
        "Makes widgets.\n",
    )
    write(
        repo_root / "specs" / "components" / SLUG / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`make_widget(name)` MUST return `{\"name\": name}`.\n",
    )
    write(
        repo_root / "specs" / "components" / SLUG / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a name \"a\"\n"
        "When make_widget is called with it\n"
        "Then the result is {\"name\": \"a\"}\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "components" / SLUG / "interface" / "library.md",
        "# Library\n\n```\nmake_widget(name: str) -> dict\n```\n",
    )
    write(repo_root / "specs" / "components" / SLUG / "constraints.md", "# Constraints\n\nNone.\n")


def build_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    prelude = log_prelude(log_path)

    # provenance-checker
    write(
        gen / "provenance-checker" / "provenance_checker.py",
        prelude
        + "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_HASH\n"
        "        self.spec_bundle_parts = {'spec': SPEC_HASH, 'dependency_code': SPEC_HASH}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@3.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3',\n"
        "            'secret_scanner': 'secret_scanner@4.0.0',\n"
        "            'generator': 'generator@3.2.0+v12',\n"
        "        }\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance-checker.current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance-checker.current_provenance_key ' + component_id)\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance-checker.check_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance-checker.check_sealed_provenance ' + component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    # spec-reviewer
    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        prelude
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec-reviewer.open_contradictions ' + component_id)\n"
        "    return []\n",
    )

    # spec-bundle-assembler
    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        prelude
        + "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec-bundle-assembler.assemble ' + component_id + ' ' + mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': SPEC_HASH,\n"
        "        'spec': 'Makes widgets.',\n"
        "        'interface': 'make_widget(name: str) -> dict',\n"
        "        'constraints': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': SPEC_HASH, 'dependency_code': SPEC_HASH},\n"
        "    }\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    # generation-loop: writes the component's files the way generation does
    write(
        gen / "generation-loop" / "generation_loop.py",
        prelude
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        "SPEC_HASH = " + repr(SPEC_HASH) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('generation-loop.make_closures')\n"
        "\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': 'ok'}\n"
        "\n"
        "    return (test_author, judge)\n"
        "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        "                 allow_unisolated_exec=False, on_attempt=None):\n"
        "    _log('generation-loop.run_attempts ' + component_id)\n"
        "    slug = component_id[len('comp-'):]\n"
        "    out = os.path.join(str(repo_root), 'gen', slug)\n"
        "    os.makedirs(out, exist_ok=True)\n"
        "    for rel, content in FILES.items():\n"
        "        path = os.path.join(out, rel)\n"
        "        os.makedirs(os.path.dirname(path), exist_ok=True)\n"
        "        with open(path, 'w', encoding='utf-8', newline='') as f:\n"
        "            f.write(content)\n"
        "    cache = os.path.join(out, '__pycache__')\n"
        "    os.makedirs(cache, exist_ok=True)\n"
        "    with open(os.path.join(cache, 'widget.cpython-313.pyc'), 'wb') as f:\n"
        "        f.write(b'\\x00bytecode')\n"
        "    generation_result = {\n"
        "        'component_id': component_id, 'spec_bundle_hash': SPEC_HASH, 'model': model,\n"
        "        'prompt_version': 'v12', 'cache_hit': False, 'files': dict(FILES),\n"
        "        'model_call_error': None, 'refused': None, 'retry_feedback': retry_feedback,\n"
        "        'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    verification_report = {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        "        'interface_drift': False, 'mutation_score': 1.0, 'mutation_error': None,\n"
        "        'mutation_threshold': 0.8, 'mutation_mutants': 2, 'mutation_killed': 2,\n"
        "        'mutation_survivors': [], 'assets': [], 'drivers': [], 'overall': 'pass',\n"
        "    }\n"
        "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        "               'failed_requirements': [], 'transcript_sha256': None,\n"
        "               'reauthored_tests': []}\n"
        "    if on_attempt is not None:\n"
        "        on_attempt(attempt, generation_result, verification_report)\n"
        "    return {\n"
        "        'passed': True, 'stop_reason': 'passed', 'attempts': [attempt],\n"
        "        'generation_result': generation_result,\n"
        "        'verification_report': verification_report,\n"
        "        'surface_report': {'ok': True, 'findings': []},\n"
        "    }\n",
    )

    # provenance-tracker
    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        prelude
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    _log('provenance-tracker.write_attempt_record ' + component_id)\n",
    )

    # license-scanner
    write(
        gen / "license-scanner" / "license_scanner.py",
        prelude
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3'\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license-scanner.scan ' + component_id)\n"
        "    return {'component_id': component_id, 'gate_version': 'license_scanner@4.0.3',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    # secret-scanner
    write(
        gen / "secret-scanner" / "secret_scanner.py",
        prelude
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@4.0.0'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret-scanner.scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@4.0.0',\n"
        "            'flagged': False, 'matches': []}\n",
    )

    # provenance-writer: writes the manifest to both of its locations
    write(
        gen / "provenance-writer" / "provenance_writer.py",
        prelude
        + "def _f(value, name):\n"
        "    if value is None:\n"
        "        return None\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name)\n"
        "    return getattr(value, name, None)\n"
        "\n"
        "\n"
        "def _plain(value):\n"
        "    if value is None or isinstance(value, dict):\n"
        "        return value\n"
        "    if hasattr(value, 'to_dict'):\n"
        "        return value.to_dict()\n"
        "    return dict(vars(value))\n"
        "\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance-writer.write_provenance ' + component_id)\n"
        "    slug = component_id[len('comp-'):]\n"
        "    gr = _f(inputs, 'generation_result')\n"
        "    vr = _plain(_f(inputs, 'verification_report'))\n"
        "    attempts = _f(inputs, 'attempts')\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': _f(gr, 'spec_bundle_hash'),\n"
        "        'spec_bundle_parts': _f(inputs, 'spec_bundle_parts'),\n"
        "        'model_pin': _f(gr, 'model'),\n"
        "        'prompt_version': _f(gr, 'prompt_version'),\n"
        "        'retry_feedback': _f(gr, 'retry_feedback'),\n"
        "        'generation': {'mode': _f(gr, 'mode') or 'single',\n"
        "                       'generator_version': 'generator@3.2.0+v12',\n"
        "                       'transcript_sha256': _f(gr, 'transcript_sha256'),\n"
        "                       'turns': _f(gr, 'turns'), 'tool_calls': _f(gr, 'tool_calls'),\n"
        "                       'isolation': _f(gr, 'isolation')},\n"
        "        'attempts': attempts,\n"
        "        'attempt_history': [\n"
        "            {k: a.get(k) for k in ('number', 'outcome', 'retry_feedback',\n"
        "                                   'error_category', 'failed_requirements',\n"
        "                                   'transcript_sha256')}\n"
        "            for a in (_f(inputs, 'attempt_history') or [])],\n"
        "        'pipeline_version': 'v1',\n"
        "        'gate_versions': dict(_f(inputs, 'gate_versions') or {}),\n"
        "        'provenance_hit': bool(_f(inputs, 'provenance_hit')),\n"
        "        'generated_at': '2026-12-10T00:00:00Z',\n"
        "        'verification_run_id': slug + '-attempt-' + str(attempts),\n"
        "        'verification_report': vr,\n"
        "        'license_scan': _plain(_f(inputs, 'license_scan_result')),\n"
        "        'secret_scan': _plain(_f(inputs, 'secret_scan_result')),\n"
        "        'assets': list(_f(vr, 'assets') or []),\n"
        "        'drivers': list(_f(vr, 'drivers') or []),\n"
        "    }\n"
        "    text = json.dumps(manifest, indent=2, sort_keys=False) + '\\n'\n"
        "    for top in ('gen', 'verification'):\n"
        "        d = os.path.join(str(repo_root), top, slug)\n"
        "        os.makedirs(d, exist_ok=True)\n"
        "        with open(os.path.join(d, '.provenance.json'), 'w', encoding='utf-8') as f:\n"
        "            f.write(text)\n"
        "\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance-writer.write_sealed_provenance ' + component_id)\n",
    )


def git(repo_root, args, name, email):
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": name,
        "GIT_AUTHOR_EMAIL": email,
        "GIT_COMMITTER_NAME": name,
        "GIT_COMMITTER_EMAIL": email,
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
    })
    proc = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"] + list(args),
        cwd=str(repo_root), env=env, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def files_under(directory):
    found = set()
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit_to_gen(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is required to observe commit authorship")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    build_corpus(repo_root)
    build_fakes(repo_root, log_path)
    write(repo_root / ".gitignore", "__pycache__/\n")

    # The ratified spec change is merged by a human: the spec merge commit.
    git(repo_root, ["init", "-q"], HUMAN_NAME, HUMAN_EMAIL)
    git(repo_root, ["add", "-A"], HUMAN_NAME, HUMAN_EMAIL)
    git(repo_root, ["commit", "-q", "-m", "Spec change: widget"], HUMAN_NAME, HUMAN_EMAIL)
    spec_merge = git(repo_root, ["rev-parse", "HEAD"], HUMAN_NAME, HUMAN_EMAIL).strip()
    assert not (repo_root / "gen" / SLUG).exists()

    # The pipeline runs; nothing in this test touches gen/widget/ meanwhile.
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL, 0)

    # Every gate passes.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "provenance_hit") is False
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is False
    assert field(field(result, "secret_scan"), "flagged") is False
    assert field(result, "contradictions") == []

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert calls.count("generation-loop.run_attempts " + COMPONENT_ID) == 1
    assert calls.count("provenance-writer.write_provenance " + COMPONENT_ID) == 1

    # The pipeline's own merge commit.
    git(repo_root, ["add", "-A"], PIPELINE_NAME, PIPELINE_EMAIL)
    git(repo_root, ["commit", "-q", "-m", "hotdocs: merge comp-widget"],
        PIPELINE_NAME, PIPELINE_EMAIL)

    # Zero human-authored commits to gen/widget/ between the two merges.
    authors = git(
        repo_root,
        ["log", "--format=%an <%ae>", spec_merge + "..HEAD", "--", "gen/" + SLUG],
        PIPELINE_NAME, PIPELINE_EMAIL,
    ).splitlines()
    assert authors, "the pipeline's merge commit must touch gen/widget/"
    assert all(a == PIPELINE_NAME + " <" + PIPELINE_EMAIL + ">" for a in authors), authors

    # gen/widget/ holds only the generated files and the provenance manifest;
    # __pycache__ is ignored.
    gen_dir = repo_root / "gen" / SLUG
    expected = set(GENERATED_FILES) | {".provenance.json"}
    assert files_under(gen_dir) == expected

    committed = set(
        git(repo_root, ["ls-files", "gen/" + SLUG], PIPELINE_NAME, PIPELINE_EMAIL).splitlines()
    )
    assert committed == {"gen/" + SLUG + "/" + rel for rel in expected}

    # Each generated file is byte-for-byte what generation wrote.
    for rel, content in GENERATED_FILES.items():
        assert (gen_dir / rel).read_bytes() == content.encode("utf-8")

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == SPEC_HASH
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"