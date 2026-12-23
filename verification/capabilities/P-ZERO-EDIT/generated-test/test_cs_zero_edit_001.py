# hotdocs-criterion: sha256:a69ddeaf866f64268af25c591b6f818d6f9677f1c6d983d453523d6184f1c582
"""CS-ZERO-EDIT-001: a spec change merged through the pipeline leaves
gen/<component>/ holding only what generation wrote plus the provenance
manifest, passing every gate with no hand edit.

The pipeline run is component-gate-runner's run_component_gates driving the
real generation-loop, the real generator (with an injected mock model) and
the real provenance-writer. The remaining gates are stand-ins written under
a fresh repo_root, each matching its documented interface.
"""

import hashlib
import json
import re
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODEL = "claude-sonnet-5"
BUNDLE_HASH = "sha256:" + "a" * 64
GENERATED_FILES = {
    "widget.py": "def hello():\n    return \"hi\"\n",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def read_log(path):
    path = Path(path)
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


LOG_HELPER = (
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(entry + '\\n')\n"
    "\n"
)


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
        "# R-WIDGET-001\n\n`hello()` MUST return the string `hi`.\n",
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


def build_fakes(repo_root, log_dir):
    gen = repo_root / "gen"

    # provenance-checker: not sealed, a miss with no manifest yet.
    write(
        gen / "provenance-checker" / "provenance_checker.py",
        "LOG = " + repr(str(log_dir / "provenance_checker.log")) + "\n"
        + LOG_HELPER
        + "BUNDLE_HASH = " + repr(BUNDLE_HASH) + "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = BUNDLE_HASH\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@3.0.0',\n"
        "            'verifier': 'verifier-orchestrator@5.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.2.0+v12',\n"
        "        }\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    # spec-reviewer: no open contradictions.
    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        "LOG = " + repr(str(log_dir / "spec_reviewer.log")) + "\n"
        + LOG_HELPER
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions')\n"
        "    return []\n",
    )

    # spec-bundle-assembler: a SpecBundle readable by key and by attribute.
    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "from collections.abc import Mapping\n"
        "LOG = " + repr(str(log_dir / "spec_bundle_assembler.log")) + "\n"
        + LOG_HELPER
        + "BUNDLE_HASH = " + repr(BUNDLE_HASH) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "class SpecBundle(Mapping):\n"
        "    def __init__(self, **fields):\n"
        "        self._fields = dict(fields)\n"
        "        for name, value in fields.items():\n"
        "            setattr(self, name, value)\n"
        "    def __getitem__(self, name):\n"
        "        return self._fields[name]\n"
        "    def __iter__(self):\n"
        "        return iter(self._fields)\n"
        "    def __len__(self):\n"
        "        return len(self._fields)\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble ' + mode)\n"
        "    return SpecBundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=BUNDLE_HASH,\n"
        "        spec='# Widget\\n\\nR-WIDGET-001: hello() MUST return the string hi.',\n"
        "        interface='# Library\\n\\nhello() -> str',\n"
        "        constraints='None.',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts={'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "    )\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
        "            'covers': 'R-WIDGET-001', 'criterion_text': '', 'requirement_text': '',\n"
        "            'interface': '', 'glossary': '', 'dependency_interfaces': {}, 'testing': ''}\n",
    )

    # surface-checker: the candidate's surface matches.
    write(
        gen / "surface-checker" / "surface_checker.py",
        "LOG = " + repr(str(log_dir / "surface_checker.log")) + "\n"
        + LOG_HELPER
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface')\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    # verifier-orchestrator: every criterion passes.
    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        "LOG = " + repr(str(log_dir / "verifier_orchestrator.log")) + "\n"
        + LOG_HELPER
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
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
        "        'mutation_mutants': 0,\n"
        "        'mutation_killed': 0,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n",
    )

    # license-scanner and secret-scanner: nothing found.
    write(
        gen / "license-scanner" / "license_scanner.py",
        "LOG = " + repr(str(log_dir / "license_scanner.log")) + "\n"
        + LOG_HELPER
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )
    write(
        gen / "secret-scanner" / "secret_scanner.py",
        "LOG = " + repr(str(log_dir / "secret_scanner.log")) + "\n"
        + LOG_HELPER
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False, 'matches': []}\n",
    )

    # provenance-tracker: records attempts outside gen/.
    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        "LOG = " + repr(str(log_dir / "provenance_tracker.log")) + "\n"
        + LOG_HELPER
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return None\n",
    )

    # kind-python adapter: the python environment is ready, layout is fine.
    write(
        gen / "kind-python" / "kind_python.py",
        "import platform\n"
        "import sys\n"
        "LOG = " + repr(str(log_dir / "kind_python.log")) + "\n"
        + LOG_HELPER
        + "KIND = 'python'\n"
        "GATE_VERSION = 'kind-python@2.0.0'\n"
        "\n"
        "class AssetError(Exception):\n"
        "    pass\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    _log('layout_errors')\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "def provision(repo_root):\n"
        "    _log('provision')\n"
        "    return {'ok': True, 'reason': '',\n"
        "            'versions': {'python': platform.python_version(), 'packages': {}},\n"
        "            'lockfile_sha256': None, 'interpreter': sys.executable}\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(name, args):\n"
        "        raise AssetError('not runnable in this fixture')\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n",
    )


def make_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        match = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt)
        if match is None:
            match = re.search(r"BEGIN FILE ([0-9a-f]{32})", prompt)
        assert match is not None, "prompt states no nonce"
        nonce = match.group(1)
        text = ""
        for path, content in GENERATED_FILES.items():
            text += "-----BEGIN FILE " + nonce + ": " + path + "-----\n"
            text += content
            text += "-----END FILE " + nonce + "-----\n"
        text += "-----END REPLY " + nonce + "-----\n"
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def gen_files(code_dir):
    found = set()
    for path in code_dir.rglob("*"):
        rel = path.relative_to(code_dir)
        if "__pycache__" in rel.parts:
            continue
        if path.is_file():
            found.add(rel.as_posix())
    return found


def test_cs_zero_edit_001_pipeline_output_needs_no_human_edit(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.chdir(repo_root)

    build_corpus(repo_root)
    build_fakes(repo_root, log_dir)
    backend_log = log_dir / "backend.log"

    code_dir = repo_root / "gen" / SLUG
    assert not code_dir.exists()

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, MODEL, 0, make_backend(backend_log)
    )

    # The pipeline itself generated (no reuse) and every gate passed.
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False, field(result, "block_reason")
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True
    attempts = field(result, "attempts")
    assert len(attempts) >= 1
    assert field(attempts[-1], "outcome") == "passed"

    # The model was asked, and every gate stand-in ran.
    assert len(read_log(backend_log)) >= 1
    assert read_log(log_dir / "verifier_orchestrator.log")
    assert read_log(log_dir / "license_scanner.log")
    assert read_log(log_dir / "secret_scanner.log")

    # gen/<component>/ holds only the files generation wrote and the manifest.
    assert code_dir.is_dir()
    assert gen_files(code_dir) == set(GENERATED_FILES) | {".provenance.json"}

    # Each generated file is byte-for-byte what the model wrote: nobody edited it.
    for rel, content in GENERATED_FILES.items():
        assert (code_dir / rel).read_text(encoding="utf-8") == content

    # The manifest records exactly those files, by their generated content.
    manifest = json.loads((code_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == BUNDLE_HASH
    assert manifest["model_pin"] == MODEL
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"
    code_files = manifest["code_files"]
    gen_entries = {k: v for k, v in code_files.items() if k.startswith("gen/" + SLUG + "/")}
    expected = {
        "gen/" + SLUG + "/" + rel: "sha256:" + hashlib.sha256(content.encode("utf-8")).hexdigest()
        for rel, content in GENERATED_FILES.items()
    }
    assert gen_entries == expected

    # The verification-side copy of the manifest was written too.
    assert (repo_root / "verification" / SLUG / ".provenance.json").is_file()