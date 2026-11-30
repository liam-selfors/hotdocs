# hotdocs-criterion: sha256:b4619aa9de2ffe54004af487d98b57c79f2112a8c2ad3623f200d86a6475d242
"""CS-ZERO-EDIT-001 (P-ZERO-EDIT): a ratified, non-sealed component's spec
change goes through the pipeline (generation -> verification -> scans ->
provenance) and the resulting gen/<component>/ passes every gate holding only
the files generation wrote plus the provenance manifest, with no human edit
in between.
"""

import hashlib
import json
import os
import re
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-widget"
SLUG = "widget"
MODEL = "claude-sonnet-5"
GENERATED_PATH = "widget.py"
GENERATED_CONTENT = "def widget():\n    return 1\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fake_header(log_path, name):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "NAME = " + repr(name) + "\n"
        "\n"
        "\n"
        "def _log(event):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'module': NAME, 'event': event}) + '\\n')\n"
        "\n"
        "\n"
    )


def _build_spec_corpus(repo_root):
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
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns the number one.\n",
    )
    _write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n`widget()` MUST return `1`.\n",
    )
    _write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given nothing\n"
        "When widget() is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nwidget() -> int\n```\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")


def _build_fakes(repo_root, log_path, spec_bundle_hash):
    gen = repo_root / "gen"

    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@3.0.0",
        "verifier": "verifier-orchestrator@4.0.0",
        "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.2.0+v12",
    }
    python_asset = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": "sha256:" + "0" * 64,
        "versions": {"python": "3.12.0", "packages": "sha256:" + "1" * 64},
        "lockfile_sha256": None,
    }
    spec_bundle_parts = {
        "spec": spec_bundle_hash,
        "dependency_code": "sha256:" + "2" * 64,
    }

    # provenance-checker: not sealed, always a miss.
    _write(
        gen / "provenance-checker" / "provenance_checker.py",
        _fake_header(log_path, "provenance-checker")
        + "SPEC_BUNDLE_HASH = " + repr(spec_bundle_hash) + "\n"
        + "GATE_VERSIONS = " + repr(gate_versions) + "\n"
        + "ASSET = " + repr(python_asset) + "\n"
        + "PARTS = " + repr(spec_bundle_parts) + "\n"
        + "\n\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = SPEC_BUNDLE_HASH\n"
        "        self.spec_bundle_parts = dict(PARTS)\n"
        "        self.gate_versions = dict(GATE_VERSIONS)\n"
        "        self.assets = [dict(ASSET)]\n"
        "        self.drivers = []\n"
        "\n\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key')\n"
        "    return None\n"
        "\n\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key')\n"
        "    return _Key()\n"
        "\n\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None}\n"
        "\n\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n",
    )

    # spec-bundle-assembler: a cold bundle readable by key and attribute.
    _write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _fake_header(log_path, "spec-bundle-assembler")
        + "SPEC_BUNDLE_HASH = " + repr(spec_bundle_hash) + "\n"
        + "PARTS = " + repr(spec_bundle_parts) + "\n"
        + "\n\n"
        "class SpecBundle:\n"
        "    def __init__(self, **fields):\n"
        "        self.__dict__.update(fields)\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return self.__dict__[key]\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return self.__dict__.get(key, default)\n"
        "\n"
        "    def __contains__(self, key):\n"
        "        return key in self.__dict__\n"
        "\n"
        "    def __iter__(self):\n"
        "        return iter(self.__dict__)\n"
        "\n"
        "    def __len__(self):\n"
        "        return len(self.__dict__)\n"
        "\n"
        "    def keys(self):\n"
        "        return self.__dict__.keys()\n"
        "\n"
        "    def items(self):\n"
        "        return self.__dict__.items()\n"
        "\n\n"
        "class CriterionBundle(SpecBundle):\n"
        "    pass\n"
        "\n\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    _log('assemble')\n"
        "    return SpecBundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=SPEC_BUNDLE_HASH,\n"
        "        spec='# Widget\\n\\nR-WIDGET-001: widget() MUST return 1.',\n"
        "        interface='widget() -> int',\n"
        "        constraints='None.',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts=dict(PARTS),\n"
        "    )\n"
        "\n\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion')\n"
        "    return CriterionBundle(\n"
        "        component_id=component_id, criterion_id=criterion_id, covers='R-WIDGET-001',\n"
        "        criterion_text='', requirement_text='', interface='widget() -> int',\n"
        "        glossary='', dependency_interfaces={}, testing='')\n",
    )

    # surface-checker: candidate's surface is fine.
    _write(
        gen / "surface-checker" / "surface_checker.py",
        _fake_header(log_path, "surface-checker")
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface')\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    # verifier-orchestrator: every criterion passes; records what it saw.
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        _fake_header(log_path, "verifier-orchestrator")
        + "ASSET = " + repr(python_asset) + "\n"
        + "SLUG = " + repr(SLUG) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    code_dir = os.path.join(str(repo_root), 'gen', SLUG)\n"
        "    seen = []\n"
        "    for root, dirs, files in os.walk(code_dir):\n"
        "        dirs[:] = [d for d in dirs if d != '__pycache__']\n"
        "        for name in files:\n"
        "            rel = os.path.relpath(os.path.join(root, name), code_dir)\n"
        "            seen.append(rel.replace(os.sep, '/'))\n"
        "    _log({'verify': sorted(seen)})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'assets': [dict(ASSET)],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n",
    )

    # license-scanner: clean.
    _write(
        gen / "license-scanner" / "license_scanner.py",
        _fake_header(log_path, "license-scanner")
        + "\n"
        "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan')\n"
        "    return {'component_id': component_id,\n"
        "            'gate_version': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    # secret-scanner: clean.
    _write(
        gen / "secret-scanner" / "secret_scanner.py",
        _fake_header(log_path, "secret-scanner")
        + "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return {'scope': 'repo', 'gate_version': 'secret_scanner@0.0.0',\n"
        "            'flagged': False, 'matches': []}\n",
    )

    # provenance-tracker: records attempts outside gen/.
    _write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        _fake_header(log_path, "provenance-tracker")
        + "\n"
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    d = os.path.join(str(repo_root), '.hotdocs', 'attempts', component_id)\n"
        "    os.makedirs(d, exist_ok=True)\n"
        "    n = len(os.listdir(d)) + 1\n"
        "    with open(os.path.join(d, 'attempt-' + str(n) + '.json'), 'w', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'number': n, 'spec_bundle_hash': spec_bundle_hash}))\n"
        "    _log('write_attempt_record')\n",
    )

    # kind-python: an always-ready environment, no layout errors.
    _write(
        gen / "kind-python" / "kind_python.py",
        _fake_header(log_path, "kind-python")
        + "import sys\n"
        "\n"
        "KIND = 'python'\n"
        "GATE_VERSION = 'kind-python@1.0.0'\n"
        "\n\n"
        "class AssetError(Exception):\n"
        "    pass\n"
        "\n\n"
        "def layout_errors(asset_file):\n"
        "    _log('layout_errors')\n"
        "    return []\n"
        "\n\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n\n"
        "def provision(repo_root):\n"
        "    _log('provision')\n"
        "    return {'ok': True, 'reason': '',\n"
        "            'versions': {'python': '3.12.0', 'packages': 'sha256:' + '1' * 64},\n"
        "            'lockfile_sha256': None, 'interpreter': sys.executable}\n"
        "\n\n"
        "def asset_runner(asset_file):\n"
        "    def run(name, args):\n"
        "        raise AssetError('not runnable in this fixture')\n"
        "    return run\n"
        "\n\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
        "\n\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n",
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _listing(code_dir):
    out = set()
    for p in code_dir.rglob("*"):
        rel = p.relative_to(code_dir)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out.add(rel.as_posix())
    return out


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake-calls.log"

    spec_bundle_hash = "sha256:" + hashlib.sha256(b"widget spec v2").hexdigest()

    _build_spec_corpus(repo_root)
    _build_fakes(repo_root, log_path, spec_bundle_hash)

    code_dir = repo_root / "gen" / SLUG
    assert not code_dir.exists()

    model_calls = []

    def mock_backend(prompt, model, **params):
        model_calls.append(model)
        found = re.search(r"-----BEGIN FILE ([0-9a-f]{32}): ", prompt)
        assert found, "prompt does not state a begin marker with a nonce"
        nonce = found.group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": " + GENERATED_PATH + "-----\n"
            + GENERATED_CONTENT
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    result = component_gate_runner.run_component_gates(
        COMPONENT_ID,
        repo_root,
        MODEL,
        0,
        mock_backend,
        max_attempts=1,
    )

    # The model was actually asked; no one but the pipeline produced the code.
    assert model_calls, "generation never called the model"

    # Every gate passed.
    assert field(result, "component_id") == COMPONENT_ID
    assert field(result, "provenance_hit") is False
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "model_call_error") is None
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True

    # Verification ran against exactly what generation wrote.
    log = _read_log(log_path)
    verify_events = [
        e["event"]["verify"]
        for e in log
        if e["module"] == "verifier-orchestrator" and isinstance(e["event"], dict)
    ]
    assert verify_events, "verification never ran"
    assert verify_events[-1] == [GENERATED_PATH]

    # gen/<component>/ holds only generation's files and the provenance manifest.
    assert _listing(code_dir) == {GENERATED_PATH, ".provenance.json"}

    # Generation's file is untouched, byte for byte.
    assert (code_dir / GENERATED_PATH).read_bytes() == GENERATED_CONTENT.encode("utf-8")

    # The provenance manifest records this spec bundle and the passing gates.
    manifest = json.loads((code_dir / ".provenance.json").read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == spec_bundle_hash
    assert manifest["model_pin"] == MODEL
    assert manifest["verification_report"]["overall"] == "pass"
    assert manifest["license_scan"]["blocked"] is not True
    assert manifest["secret_scan"]["flagged"] is not True

    mirror = repo_root / "verification" / SLUG / ".provenance.json"
    assert mirror.is_file()
    assert json.loads(mirror.read_text(encoding="utf-8"))["spec_bundle_hash"] == spec_bundle_hash