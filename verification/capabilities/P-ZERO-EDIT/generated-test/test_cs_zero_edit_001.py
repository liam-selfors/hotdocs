# hotdocs-criterion: sha256:30ade493cf8ad1318795e1349a89500e2f2644037b4044903d72cc77646ae03f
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
BUNDLE_HASH = "sha256:" + "a" * 64
PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
GENERATED_FILES = {
    "widget.py": "def make_widget(name):\n    return 'widget:' + name\n",
}

HUMAN_NAME = "Spec Author"
HUMAN_EMAIL = "spec.author@example.test"
PIPELINE_NAME = "hotdocs-pipeline"
PIPELINE_EMAIL = "pipeline@hotdocs.invalid"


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
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a labelled thing a caller names.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: ratified\n"
        "owners: [pipeline-team]\n"
        "last_ratified_commit: 0000000\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Builds widget labels from names.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "`make_widget(name)` MUST return the text `widget:` followed by `name`.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the name \"bolt\"\n"
        "When make_widget is called with that name\n"
        "Then the result is \"widget:bolt\"\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "make_widget(name: str) -> str\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNo network access.\n")
    write(
        repo_root / "specs" / "product" / "P-WIDGET.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget Labels\n"
        "status: ratified\n"
        "owners: [pipeline-team]\n"
        "last_ratified_commit: 0000000\n"
        "---\n"
        "\n"
        "# Widget Labels\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A caller gets a widget label for a name.\n"
        "\n"
        "## Capability scenario\n"
        "\n"
        "### CS-WIDGET-001\n"
        "Covers: P-WIDGET\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the name \"bolt\"\n"
        "When a widget label is made for it\n"
        "Then the label is \"widget:bolt\"\n"
        "```\n",
    )


LOG_HELPER = (
    "def _log(line):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(line + '\\n')\n"
    "\n"
)

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@3.0.0",
    "verifier": "verifier-orchestrator@5.0.0",
    "license_scanner": "license_scanner@4.0.3+test",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.2.0+v12",
}

ASSETS = [{
    "kind": "python", "path": ".", "definition_sha256": None,
    "adapter_sha256": "sha256:" + "d" * 64, "versions": {"python": "3.14.6"},
    "lockfile_sha256": None,
}]


def header(log):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "BUNDLE_HASH = " + repr(BUNDLE_HASH) + "\n"
        "PARTS = " + repr(PARTS) + "\n"
        "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        "ASSETS = " + repr(ASSETS) + "\n"
        "FILES = " + repr(GENERATED_FILES) + "\n"
        "\n" + LOG_HELPER
    )


FAKE_PROVENANCE_CHECKER = (
    "class ProvenanceKey:\n"
    "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
    "        self.spec_bundle_hash = spec_bundle_hash\n"
    "        self.spec_bundle_parts = spec_bundle_parts\n"
    "        self.gate_versions = gate_versions\n"
    "        self.assets = assets\n"
    "        self.drivers = drivers\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key ' + component_id)\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key ' + component_id)\n"
    "    return ProvenanceKey(BUNDLE_HASH, dict(PARTS), dict(GATE_VERSIONS), list(ASSETS), [])\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance ' + component_id)\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
    "            'environment_error': None, 'code_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance ' + component_id)\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
    "            'owners': None, 'source_hash': None, 'written_at': None}\n"
)

FAKE_SPEC_REVIEWER = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions ' + component_id)\n"
    "    return []\n"
)

FAKE_ASSEMBLER = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble ' + component_id + ' ' + mode)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': BUNDLE_HASH,\n"
    "            'spec': 'Widget spec', 'interface': 'make_widget(name: str) -> str',\n"
    "            'constraints': 'No network access.', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {},\n"
    "            'glossary': 'Widget', 'hint_code': None if mode == 'cold' else dict(FILES),\n"
    "            'spec_bundle_parts': dict(PARTS)}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion ' + criterion_id)\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
    "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
    "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "            'testing': '', 'fixtures': {}}\n"
)

FAKE_GENERATOR = (
    "GATE_VERSION = 'generator@3.2.0'\n"
    "PROMPT_VERSION = 'v12'\n"
    "\n"
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    component_id = bundle['component_id']\n"
    "    if bundle['hint_code'] is None:\n"
    "        out = Path(repo_root) / 'gen' / component_id[len('comp-'):]\n"
    "        out.mkdir(parents=True, exist_ok=True)\n"
    "        for rel, text in FILES.items():\n"
    "            target = out / rel\n"
    "            target.parent.mkdir(parents=True, exist_ok=True)\n"
    "            target.write_text(text, encoding='utf-8')\n"
    "            _log('generator-wrote ' + rel)\n"
    "    _log('generate ' + component_id)\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': bundle['spec_bundle_hash'],\n"
    "            'model': model, 'prompt_version': PROMPT_VERSION, 'cache_hit': False,\n"
    "            'files': dict(FILES), 'model_call_error': None, 'refused': None,\n"
    "            'retry_feedback': retry_feedback, 'mode': 'single',\n"
    "            'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None}\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log('commit_cache')\n"
    "    return None\n"
)

FAKE_SURFACE_CHECKER = (
    "GATE_VERSION = 'surface-checker@1.2.0'\n"
    "\n"
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    _log('check_surface ' + component_id)\n"
    "    return {'ok': True, 'findings': []}\n"
)

FAKE_VERIFIER = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify ' + component_id)\n"
    "    return {'component_id': component_id,\n"
    "            'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
    "                          'kind': 'generated-test', 'result': 'pass'}],\n"
    "            'requirement_results': {'R-WIDGET-001': 'pass'},\n"
    "            'interface_drift': False, 'interface_drift_findings': [],\n"
    "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
    "            'mutation_mutants': 2, 'mutation_killed': 2, 'mutation_survivors': [],\n"
    "            'assets': list(ASSETS), 'drivers': [], 'overall': 'pass'}\n"
)

FAKE_TRACKER = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log('write_attempt_record ' + component_id)\n"
    "    return None\n"
)

FAKE_LICENSE = (
    "def gate_version(repo_root):\n"
    "    return GATE_VERSIONS['license_scanner']\n"
    "\n"
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan ' + component_id)\n"
    "    return {'component_id': component_id, 'gate_version': GATE_VERSIONS['license_scanner'],\n"
    "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n"
)

FAKE_SECRET = (
    "def gate_version(repo_root):\n"
    "    return GATE_VERSIONS['secret_scanner']\n"
    "\n"
    "def scan(repo_root):\n"
    "    _log('secret_scan')\n"
    "    return {'scope': 'repo', 'gate_version': GATE_VERSIONS['secret_scanner'],\n"
    "            'flagged': False, 'matches': []}\n"
)


def install_fakes(repo_root, log):
    fakes = {
        "provenance-checker": FAKE_PROVENANCE_CHECKER,
        "spec-reviewer": FAKE_SPEC_REVIEWER,
        "spec-bundle-assembler": FAKE_ASSEMBLER,
        "generator": FAKE_GENERATOR,
        "surface-checker": FAKE_SURFACE_CHECKER,
        "verifier-orchestrator": FAKE_VERIFIER,
        "provenance-tracker": FAKE_TRACKER,
        "license-scanner": FAKE_LICENSE,
        "secret-scanner": FAKE_SECRET,
    }
    for slug, body in fakes.items():
        module = slug.replace("-", "_")
        write(repo_root / "gen" / slug / (module + ".py"), header(log) + "\n" + body)


def git(repo_root, home, *args, author=None):
    env = dict(os.environ)
    env["HOME"] = str(home)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    name, email = author or (HUMAN_NAME, HUMAN_EMAIL)
    env["GIT_AUTHOR_NAME"] = name
    env["GIT_AUTHOR_EMAIL"] = email
    env["GIT_COMMITTER_NAME"] = name
    env["GIT_COMMITTER_EMAIL"] = email
    proc = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"] + list(args),
        cwd=str(repo_root), env=env, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def lint_fixture(repo_root):
    gen = next(p for p in Path(component_gate_runner.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec_linter = load_module(path, "spec_linter")
    report = spec_linter.lint(None, repo_root)
    assert field(report, "hard_failures") == 0


def files_under(directory):
    found = set()
    for p in directory.rglob("*"):
        if p.is_file():
            rel = p.relative_to(directory)
            if "__pycache__" in rel.parts:
                continue
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit_to_gen(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("git is required to observe commits to gen/<component>/")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    log = tmp_path / "calls.log"

    # Given: a ratified, non-sealed component with complete, agent-checkable criteria.
    build_corpus(repo_root)
    install_fakes(repo_root, log)
    write(repo_root / ".gitignore", "__pycache__/\n")

    # Pipeline step: lint.
    lint_fixture(repo_root)

    # The spec change is merged (by a human).
    git(repo_root, home, "init", "-q")
    git(repo_root, home, "add", "-A")
    git(repo_root, home, "commit", "-q", "-m", "Spec change for widget")
    spec_merge = git(repo_root, home, "rev-parse", "HEAD").strip()
    assert not (repo_root / "gen" / SLUG).exists()

    # When: the pipeline runs generation -> verification -> scans -> provenance.
    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, MODEL)

    # The pipeline's own merge commit.
    git(repo_root, home, "add", "-A", author=(PIPELINE_NAME, PIPELINE_EMAIL))
    git(repo_root, home, "commit", "-q", "-m", "hotdocs pipeline merge for comp-widget",
        author=(PIPELINE_NAME, PIPELINE_EMAIL))
    pipeline_merge = git(repo_root, home, "rev-parse", "HEAD").strip()

    calls = log.read_text(encoding="utf-8").splitlines()
    assert any(c.startswith("generate ") for c in calls)
    assert any(c.startswith("verify ") for c in calls)
    assert any(c.startswith("license_scan ") for c in calls)
    assert "secret_scan" in calls

    # Then: every gate passes.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(result, "contradictions") == []
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is False

    # ... with zero human-authored commits to gen/<component>/ between the two merges.
    authors = git(
        repo_root, home, "log", "--format=%an <%ae>",
        spec_merge + ".." + pipeline_merge, "--", "gen/" + SLUG,
    ).splitlines()
    assert authors, "the pipeline's merge commit should carry gen/widget/"
    assert all(a == PIPELINE_NAME + " <" + PIPELINE_EMAIL + ">" for a in authors), authors

    # ... and gen/<component>/ holds only the generated files and the provenance manifest.
    generated = {
        c[len("generator-wrote "):] for c in calls if c.startswith("generator-wrote ")
    }
    assert generated == set(GENERATED_FILES)
    expected = generated | {".provenance.json"}

    gen_dir = repo_root / "gen" / SLUG
    assert files_under(gen_dir) == expected
    for rel, text in GENERATED_FILES.items():
        assert (gen_dir / rel).read_text(encoding="utf-8") == text
    manifest = json.loads((gen_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)

    tracked = set()
    for line in git(repo_root, home, "ls-tree", "-r", "--name-only", pipeline_merge,
                    "--", "gen/" + SLUG).splitlines():
        rel = Path(line).relative_to("gen/" + SLUG)
        if "__pycache__" in rel.parts:
            continue
        tracked.add(rel.as_posix())
    assert tracked == expected