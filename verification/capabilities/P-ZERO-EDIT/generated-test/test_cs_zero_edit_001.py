# hotdocs-criterion: sha256:54044da9c8525f0102fa2bf1dc5214b0e7db01ed17a35e2cd4e841219501def0
"""CS-ZERO-EDIT-001 (covers P-ZERO-EDIT).

A ratified, non-sealed component with a complete, agent-checkable acceptance
criterion goes through the pipeline (generation -> surface check ->
verification -> scans -> provenance) via `component_gate_runner`. No human
step happens between the spec merge commit and the pipeline's own merge
commit. The resulting gen/<component>/ passes every gate and holds only the
files generation wrote plus the provenance manifest. A __pycache__ directory
is ignored.

The pipeline's orchestration (component-gate-runner, generation-loop,
provenance-writer) is the real code. The dependencies that would need a real
model or a real corpus toolchain are stand-ins written as flat modules under
the fixture's own gen/<slug>/. Each one matches its documented signature and
return shape.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODULE = "widget"
MODEL = "claude-sonnet-5"
BUNDLE_HASH = "sha256:" + "ab" * 32
BUNDLE_PARTS = {"spec": "sha256:" + "01" * 32, "dependency_code": "sha256:" + "02" * 32}
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@3.0.0",
    "verifier": "verifier-orchestrator@4.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.2.0+v12",
}
PYTHON_ASSET = {
    "kind": "python",
    "path": ".",
    "definition_sha256": None,
    "adapter_sha256": "sha256:" + "cd" * 32,
    "versions": {"python": "3.14.6"},
    "lockfile_sha256": None,
}
WIDGET_SOURCE = "def shout(text):\n    return text.upper()\n"

PIPELINE_AUTHOR = "hotdocs-pipeline"
HUMAN_AUTHOR = "Spec Author"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --------------------------------------------------------------------------
# Fixture corpus
# --------------------------------------------------------------------------

def build_corpus(repo_root):
    write(repo_root / ".gitignore", "__pycache__/\n")
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Shout** - to return text upper-cased.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-ZERO-EDIT.md",
        "---\n"
        "id: P-ZERO-EDIT\n"
        "title: Zero-Human-Edit Merge\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Zero-Human-Edit Merge\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A ratified spec change merges with no hand edit to gen/.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "owners: [widget-team]\n"
        "last_ratified_commit: 0000000\n"
        "depends_on: []\n"
        "realizes: [P-ZERO-EDIT]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Shouts text.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`shout(text)` MUST return `text` upper-cased.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the text \"hi\"\n"
        "When shout is called with it\n"
        "Then the result is \"HI\"\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nshout(text: str) -> str\n```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")


# --------------------------------------------------------------------------
# Stand-in dependency modules (flat shape, under the fixture's gen/)
# --------------------------------------------------------------------------

LOG_HELPER = (
    "def _log(line):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
    "\n"
    "def _get(value, name):\n"
    "    if isinstance(value, dict):\n"
    "        return value.get(name)\n"
    "    return getattr(value, name, None)\n"
    "\n"
    "\n"
    "def _slug(component_id):\n"
    "    return component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
    "\n"
    "\n"
)


def header(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "from types import SimpleNamespace\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        + LOG_HELPER
    )


def fake_provenance_checker(log_path):
    return (
        header(log_path)
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "BUNDLE_HASH = " + repr(BUNDLE_HASH) + "\n"
        + "BUNDLE_PARTS = " + repr(BUNDLE_PARTS) + "\n"
        + "PYTHON_ASSET = " + repr(PYTHON_ASSET) + "\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    return SimpleNamespace(\n"
        "        spec_bundle_hash=BUNDLE_HASH,\n"
        "        spec_bundle_parts=dict(BUNDLE_PARTS),\n"
        "        gate_versions=dict(GATE_VERSIONS),\n"
        "        assets=[dict(PYTHON_ASSET)],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None}\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )


def fake_spec_bundle_assembler(log_path):
    return (
        header(log_path)
        + "BUNDLE_HASH = " + repr(BUNDLE_HASH) + "\n"
        + "BUNDLE_PARTS = " + repr(BUNDLE_PARTS) + "\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble ' + component_id + ' ' + mode)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': BUNDLE_HASH,\n"
        "        'spec': 'shout(text) MUST return text upper-cased.',\n"
        "        'interface': 'shout(text: str) -> str',\n"
        "        'constraints': 'None.',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': dict(BUNDLE_PARTS),\n"
        "    }\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-WIDGET-001',\n"
        "        'criterion_text': '',\n"
        "        'requirement_text': '',\n"
        "        'interface': 'shout(text: str) -> str',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n"
    )


def fake_generator(log_path):
    return (
        header(log_path)
        + "WIDGET_SOURCE = " + repr(WIDGET_SOURCE) + "\n"
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    base = Path(repo_root) / 'gen' / _slug(component_id)\n"
        "    for rel, content in files.items():\n"
        "        target = base / rel\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(content, encoding='utf-8')\n"
        "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    component_id = bundle['component_id']\n"
        "    module = _slug(component_id).replace('-', '_')\n"
        "    files = {module + '.py': WIDGET_SOURCE}\n"
        "    write_files(component_id, files, repo_root=repo_root)\n"
        "    _log('generate ' + component_id + ' ' + json.dumps(sorted(files)))\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
        "        'model': model,\n"
        "        'prompt_version': PROMPT_VERSION,\n"
        "        'cache_hit': False,\n"
        "        'files': files,\n"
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
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )


def fake_surface_checker(log_path):
    return (
        header(log_path)
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface ' + component_id)\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def fake_verifier_orchestrator(log_path):
    return (
        header(log_path)
        + "PYTHON_ASSET = " + repr(PYTHON_ASSET) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    slug = _slug(component_id)\n"
        "    path = Path(repo_root) / 'gen' / slug / (slug.replace('-', '_') + '.py')\n"
        "    ok = False\n"
        "    if path.is_file():\n"
        "        namespace = {}\n"
        "        exec(compile(path.read_text(encoding='utf-8'), str(path), 'exec'), namespace)\n"
        "        shout = namespace.get('shout')\n"
        "        ok = callable(shout) and shout('hi') == 'HI'\n"
        "    result = 'pass' if ok else 'fail'\n"
        "    _log('verify ' + component_id + ' ' + result)\n"
        "    criterion = {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                 'kind': 'generated-test', 'result': result}\n"
        "    if not ok:\n"
        "        criterion['failure_origin'] = 'implementation'\n"
        "        criterion['failure_detail'] = {'message': 'shout failed', 'expected': 'HI', 'actual': None}\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [criterion],\n"
        "        'requirement_results': {'R-WIDGET-001': result},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0 if ok else None,\n"
        "        'mutation_error': None,\n"
        "        'assets': [dict(PYTHON_ASSET)],\n"
        "        'drivers': [],\n"
        "        'overall': result,\n"
        "    }\n"
    )


def fake_license_scanner(log_path):
    return (
        header(log_path)
        + "GATE = 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return GATE\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan ' + component_id)\n"
        "    return {'component_id': component_id, 'gate_version': GATE,\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n"
    )


def fake_secret_scanner(log_path):
    return (
        header(log_path)
        + "GATE = 'secret_scanner@0.0.0'\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return GATE\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'repo', 'gate_version': GATE, 'flagged': False, 'matches': []}\n"
    )


def fake_provenance_tracker(log_path):
    return (
        header(log_path)
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    base = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    base.mkdir(parents=True, exist_ok=True)\n"
        "    number = len([p for p in base.iterdir() if p.is_file()]) + 1\n"
        "    overall = _get(verification_report, 'overall') if verification_report is not None else None\n"
        "    record = {'number': number, 'spec_bundle_hash': spec_bundle_hash, 'overall': overall}\n"
        "    (base / ('attempt-' + str(number) + '.json')).write_text(json.dumps(record), encoding='utf-8')\n"
        "    _log('write_attempt_record ' + component_id + ' ' + str(number))\n"
)


def install_fakes(repo_root, log_path):
    fakes = {
        "provenance-checker": fake_provenance_checker(log_path),
        "spec-bundle-assembler": fake_spec_bundle_assembler(log_path),
        "generator": fake_generator(log_path),
        "surface-checker": fake_surface_checker(log_path),
        "verifier-orchestrator": fake_verifier_orchestrator(log_path),
        "license-scanner": fake_license_scanner(log_path),
        "secret-scanner": fake_secret_scanner(log_path),
        "provenance-tracker": fake_provenance_tracker(log_path),
    }
    for slug, source in fakes.items():
        write(repo_root / "gen" / slug / (slug.replace("-", "_") + ".py"), source)


# --------------------------------------------------------------------------
# git helpers
# --------------------------------------------------------------------------

def git(repo_root, author, *args):
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": author,
        "GIT_AUTHOR_EMAIL": "author@example.invalid",
        "GIT_COMMITTER_NAME": author,
        "GIT_COMMITTER_EMAIL": "author@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1",
        "HOME": str(repo_root.parent),
    })
    completed = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", *args],
        cwd=str(repo_root), env=env, capture_output=True, text=True, check=True,
    )
    return completed.stdout


def files_under(directory):
    found = set()
    for path in directory.rglob("*"):
        rel = path.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


# --------------------------------------------------------------------------
# The criterion
# --------------------------------------------------------------------------

def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    build_corpus(repo_root)
    install_fakes(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    have_git = shutil.which("git") is not None
    spec_merge = None
    if have_git:
        git(repo_root, HUMAN_AUTHOR, "init", "-q")
        git(repo_root, HUMAN_AUTHOR, "add", "-A")
        git(repo_root, HUMAN_AUTHOR, "commit", "-q", "-m", "spec merge: comp-widget")
        spec_merge = git(repo_root, HUMAN_AUTHOR, "rev-parse", "HEAD").strip()

    gen_dir = repo_root / "gen" / SLUG
    # Nothing exists under gen/<component>/ before the pipeline runs: no hand-written seed.
    assert not gen_dir.exists()

    # The pipeline, alone. No human action between here and the pipeline's merge commit.
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    calls = log_path.read_text(encoding="utf-8").splitlines()

    # --- every gate passed ------------------------------------------------------
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False, field(result, "block_reason")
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
    assert len(attempts) >= 1
    assert field(attempts[-1], "outcome") == "passed"

    generate_calls = [c for c in calls if c.startswith("generate ")]
    assert generate_calls, calls
    assert any(c == "verify " + COMPONENT_ID + " pass" for c in calls), calls
    assert any(c.startswith("license_scan ") for c in calls), calls
    assert "secret_scan" in calls, calls

    # --- gen/<component>/ holds only generation's files plus the manifest ----
    written = set()
    for line in generate_calls:
        written.update(json.loads(line.split(" ", 2)[2]))
    assert written == {MODULE + ".py"}

    assert gen_dir.is_dir()
    present = files_under(gen_dir)
    assert present == written | {".provenance.json"}, present
    assert (gen_dir / (MODULE + ".py")).read_text(encoding="utf-8") == WIDGET_SOURCE

    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    assert manifest["spec_bundle_hash"] == BUNDLE_HASH
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"
    assert manifest["license_scan"]["blocked"] is False
    assert manifest["secret_scan"]["flagged"] is False

    # --- zero human-authored commits to gen/<component>/ between the merges -----
    if have_git:
        status = git(repo_root, PIPELINE_AUTHOR, "status", "--porcelain", "--", "gen/" + SLUG)
        assert status.strip(), "the pipeline left nothing to merge under gen/" + SLUG
        git(repo_root, PIPELINE_AUTHOR, "add", "-A", "--", "gen/" + SLUG)
        git(repo_root, PIPELINE_AUTHOR, "commit", "-q", "-m", "pipeline merge: comp-widget")

        authors = git(
            repo_root, PIPELINE_AUTHOR,
            "log", "--format=%an", spec_merge + "..HEAD", "--", "gen/" + SLUG,
        ).split()
        assert authors == [PIPELINE_AUTHOR], authors

        committed = set(git(
            repo_root, PIPELINE_AUTHOR, "ls-files", "--", "gen/" + SLUG,
        ).split())
        assert committed == {"gen/" + SLUG + "/" + name for name in written | {".provenance.json"}}