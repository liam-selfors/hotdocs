# hotdocs-criterion: sha256:904159f70c2b2bbb8d59a0c752d1c23ebda37251b5d676d5b803acdc076d29b5
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline yields a
gen/<component>/ that passes every gate with no human commit to it between
the spec merge and the pipeline's own merge commit, holding only the files
generation wrote plus the provenance manifest (__pycache__ ignored)."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import component_gate_runner


SLUG = "widget"
COMPONENT_ID = "comp-widget"
MODEL = "claude-sonnet-5"
SPEC_BUNDLE_HASH = "sha256:" + "ab" * 32
SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "cd" * 32, "dependency_code": "sha256:" + "ef" * 32}
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@3.0.0",
    "verifier": "verifier-orchestrator@4.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.2.0+v12",
}
GENERATED_FILES = {
    "widget.py": "from widget_shapes import SHAPES\n\n\ndef make_widget(name):\n    return {\"name\": name, \"shape\": SHAPES[0]}\n",
    "widget_shapes.py": "SHAPES = (\"round\", \"square\")\n",
}
SPEC_AUTHOR = "Spec Author"
PIPELINE_AUTHOR = "hotdocs-pipeline"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


# ---------------------------------------------------------------- fixture corpus

def build_spec_corpus(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** - a named shape.\n")
    write(
        repo_root / "specs" / "product" / "P-WIDGETS.md",
        "---\n"
        "id: P-WIDGETS\n"
        "title: Widgets\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "---\n\n"
        "# Widgets\n\n## Purpose\n\nMake widgets.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-WIDGETS]\n"
        "---\n\n"
        "# Widget\n\n## Purpose\n\nBuilds a widget from a name.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`make_widget(name)` MUST return a dict whose `name` is `name`.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given the name \"bolt\"\n"
        "When make_widget is called with it\n"
        "Then the result's name is \"bolt\"\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nmake_widget(name: str) -> dict\n```\n")
    write(comp / "constraints.md", "# Constraints\n\nNo network access.\n")


# ---------------------------------------------------------------- fake dependencies

def build_fakes(repo_root, log_path):
    head = (
        "import json\n"
        "from pathlib import Path\n"
        "from types import SimpleNamespace\n\n"
        "LOG = " + repr(str(log_path)) + "\n\n\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry, sort_keys=True) + '\\n')\n\n\n"
    )

    write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        head
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n\n\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        + "    return None\n\n\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        + "    return SimpleNamespace(\n"
        + "        spec_bundle_hash=SPEC_BUNDLE_HASH,\n"
        + "        spec_bundle_parts=dict(SPEC_BUNDLE_PARTS),\n"
        + "        gate_versions=dict(GATE_VERSIONS),\n"
        + "        assets=[],\n"
        + "        drivers=[],\n"
        + "    )\n\n\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        + "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n\n\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        + "            'source_hash': None, 'written_at': None}\n",
    )

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        head
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        + "        'spec': 'make_widget(name) returns a dict whose name is name.',\n"
        + "        'interface': 'make_widget(name: str) -> dict',\n"
        + "        'constraints': 'No network access.',\n"
        + "        'dependency_interfaces': {},\n"
        + "        'dependency_context': {},\n"
        + "        'dependency_usage': {},\n"
        + "        'vars': {},\n"
        + "        'glossary': 'Widget - a named shape.',\n"
        + "        'hint_code': None,\n"
        + "        'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + ",\n"
        + "    }\n\n\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    raise AssertionError('not used')\n",
    )

    write(
        repo_root / "gen" / "generation-loop" / "generation_loop.py",
        head
        + "FILES = " + repr(GENERATED_FILES) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        + "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        + "                      'missing_asset', 'malformed_layout')\n\n\n"
        + "class AttemptLoopResult:\n"
        + "    def __init__(self, passed, stop_reason, attempts, generation_result,\n"
        + "                 verification_report, surface_report):\n"
        + "        self.passed = passed\n"
        + "        self.stop_reason = stop_reason\n"
        + "        self.attempts = attempts\n"
        + "        self.generation_result = generation_result\n"
        + "        self.verification_report = verification_report\n"
        + "        self.surface_report = surface_report\n\n"
        + "    def to_dict(self):\n"
        + "        return {'passed': self.passed, 'stop_reason': self.stop_reason,\n"
        + "                'attempts': self.attempts, 'generation_result': self.generation_result,\n"
        + "                'verification_report': self.verification_report,\n"
        + "                'surface_report': self.surface_report}\n\n\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    def test_author(bundle):\n"
        + "        raise AssertionError('not used')\n"
        + "    def judge(bundle):\n"
        + "        raise AssertionError('not used')\n"
        + "    return (test_author, judge)\n\n\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None,\n"
        + "                 allow_unisolated_exec=False, on_attempt=None):\n"
        + "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        + "    out = Path(repo_root) / 'gen' / slug\n"
        + "    for rel, text in FILES.items():\n"
        + "        p = out / rel\n"
        + "        p.parent.mkdir(parents=True, exist_ok=True)\n"
        + "        p.write_bytes(text.encode('utf-8'))\n"
        + "    generation_result = {\n"
        + "        'component_id': component_id,\n"
        + "        'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
        + "        'model': model,\n"
        + "        'prompt_version': 'v12',\n"
        + "        'cache_hit': False,\n"
        + "        'files': dict(FILES),\n"
        + "        'model_call_error': None,\n"
        + "        'refused': None,\n"
        + "        'retry_feedback': retry_feedback,\n"
        + "        'mode': mode,\n"
        + "        'transcript_sha256': None,\n"
        + "        'turns': 1,\n"
        + "        'tool_calls': 0,\n"
        + "        'isolation': None,\n"
        + "    }\n"
        + "    verification_report = {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        + "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        + "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        + "        'interface_drift': False,\n"
        + "        'mutation_score': 1.0,\n"
        + "        'mutation_error': None,\n"
        + "        'assets': [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        + "                    'adapter_sha256': 'sha256:' + '12' * 32,\n"
        + "                    'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}],\n"
        + "        'drivers': [],\n"
        + "        'overall': 'pass',\n"
        + "    }\n"
        + "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
        + "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
        + "               'failed_requirements': [], 'transcript_sha256': None,\n"
        + "               'reauthored_tests': []}\n"
        + "    if on_attempt is not None:\n"
        + "        on_attempt(attempt, generation_result, verification_report)\n"
        + "    _log({'call': 'run_attempts', 'component_id': component_id, 'files': sorted(FILES)})\n"
        + "    return AttemptLoopResult(True, 'passed', [attempt], generation_result,\n"
        + "                             verification_report, {'ok': True, 'findings': []})\n",
    )

    write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        head
        + "def write_attempt_record(component_id, generation_result, verification_report,\n"
        + "                         spec_bundle_hash, repo_root):\n"
        + "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        + "    d.mkdir(parents=True, exist_ok=True)\n"
        + "    n = len(list(d.iterdir())) + 1\n"
        + "    (d / ('attempt-' + str(n) + '.json')).write_text(\n"
        + "        json.dumps({'spec_bundle_hash': spec_bundle_hash}), encoding='utf-8')\n"
        + "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n",
    )

    write(
        repo_root / "gen" / "license-scanner" / "license_scanner.py",
        head
        + "def gate_version(repo_root):\n"
        + "    return " + repr(GATE_VERSIONS["license_scanner"]) + "\n\n\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        + "    return {'component_id': component_id,\n"
        + "            'gate_version': " + repr(GATE_VERSIONS["license_scanner"]) + ",\n"
        + "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        head
        + "def gate_version(repo_root):\n"
        + "    return " + repr(GATE_VERSIONS["secret_scanner"]) + "\n\n\n"
        + "def scan(repo_root):\n"
        + "    _log({'call': 'secret_scan'})\n"
        + "    return {'scope': 'repo', 'gate_version': " + repr(GATE_VERSIONS["secret_scanner"]) + ",\n"
        + "            'flagged': False, 'matches': []}\n",
    )


# ---------------------------------------------------------------- git helpers

def git(repo_root, *args, author=None):
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["HOME"] = str(repo_root)
    cmd = ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=" + os.devnull]
    if author is not None:
        cmd += ["-c", "user.name=" + author, "-c", "user.email=" + author.replace(" ", ".").lower() + "@example.invalid"]
    cmd += list(args)
    proc = subprocess.run(cmd, cwd=str(repo_root), env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def gen_files(gen_dir):
    found = set()
    for p in gen_dir.rglob("*"):
        rel = p.relative_to(gen_dir)
        if "__pycache__" in rel.parts or not p.is_file():
            continue
        found.add(rel.as_posix())
    return found


# ---------------------------------------------------------------- the scenario

@pytest.mark.skipif(shutil.which("git") is None, reason="git is required to observe commits")
def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    build_spec_corpus(repo_root)
    build_fakes(repo_root, log_path)
    write(repo_root / ".gitignore", "__pycache__/\n")

    # The spec merge, by a human.
    git(repo_root, "init", "-q")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "Spec change: widget", author=SPEC_AUTHOR)
    spec_merge = git(repo_root, "rev-parse", "HEAD").strip()

    gen_dir = repo_root / "gen" / SLUG
    assert not gen_dir.exists()

    # The pipeline: generation -> verification -> scans -> provenance.
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    names = [c["call"] for c in calls]
    assert "run_attempts" in names
    assert "license_scan" in names
    assert "secret_scan" in names

    # Every gate passes.
    assert field(result, "blocked") is False
    assert field(result, "provenance_hit") is False
    assert field(result, "block_reason") is None
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True

    # Python writes __pycache__ on import: no one's file, ignored.
    old_flag = sys.dont_write_bytecode
    sys.dont_write_bytecode = False
    sys.path.insert(0, str(gen_dir))
    try:
        module = load_module(gen_dir / "widget.py", "widget")
        assert module.make_widget("bolt")["name"] == "bolt"
    finally:
        sys.path.remove(str(gen_dir))
        sys.modules.pop("widget", None)
        sys.modules.pop("widget_shapes", None)
        sys.dont_write_bytecode = old_flag

    # gen/<component>/ holds only what generation wrote, plus the manifest.
    assert gen_files(gen_dir) == set(GENERATED_FILES) | {".provenance.json"}
    for rel, text in GENERATED_FILES.items():
        assert (gen_dir / rel).read_bytes() == text.encode("utf-8")
    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert manifest["verification_report"]["overall"] == "pass"

    # The pipeline's own merge commit.
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-q", "-m", "hotdocs pipeline: regenerate comp-widget", author=PIPELINE_AUTHOR)

    authors = [a for a in git(repo_root, "log", "--format=%an", spec_merge + "..HEAD", "--", "gen/" + SLUG).splitlines() if a]
    assert authors, "the pipeline's merge commit must touch gen/" + SLUG
    assert set(authors) == {PIPELINE_AUTHOR}, "a human committed to gen/" + SLUG + ": " + repr(authors)

    committed = {
        p[len("gen/" + SLUG + "/"):]
        for p in git(repo_root, "ls-tree", "-r", "--name-only", "HEAD", "gen/" + SLUG).splitlines()
        if p
    }
    assert committed == set(GENERATED_FILES) | {".provenance.json"}