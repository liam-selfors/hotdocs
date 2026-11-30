# hotdocs-criterion: sha256:ecd41881020b3e43932c1e60d927657ce97936d62dd6ceb36e010137d8abf253
"""CS-ZERO-EDIT-001 (P-ZERO-EDIT): a ratified, non-sealed spec change merged
through the pipeline yields a gen/<component>/ that passes every gate and
holds only the files generation wrote plus the provenance manifest, with no
human edit in between (a __pycache__ directory is ignored)."""

import importlib.util
import json
import re
import sys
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


COMPONENT_ID = "comp-greet"
SLUG = "greet"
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

GENERATED_CONTENT = (
    '"""Greeting component."""\n'
    "\n"
    "\n"
    "def greet(name):\n"
    '    return "Hello, " + name + "!"\n'
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_spec_corpus(repo_root):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: comp-greet\n"
        "title: Greet\n"
        "status: ratified\n"
        "last_ratified_commit: 0000000\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Greet\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a greeting for a name.\n",
    )
    write(
        comp / "requirements" / "R-GREET-001.md",
        "# R-GREET-001\n\n`greet(name)` MUST return the text `Hello, <name>!`.\n",
    )
    write(
        comp / "acceptance" / "AC-GREET-001.md",
        "# AC-GREET-001\n"
        "\n"
        "Covers: R-GREET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the name \"Ada\"\n"
        "When greet is called with it\n"
        "Then the result is \"Hello, Ada!\"\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\nOne module file, `greet.py`.\n\n```\ngreet(name: str) -> str\n```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nStandard library only.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Greeting** - a short salutation.\n")


def write_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    log_line = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(entry + '\\n')\n"
        "\n"
        "\n"
    )

    # provenance-checker
    write(
        gen / "provenance-checker" / "provenance_checker.py",
        "import types\n"
        + log_line
        + "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance-checker.current_sealed_key')\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance-checker.current_provenance_key')\n"
        "    return types.SimpleNamespace(\n"
        "        spec_bundle_hash=" + repr(SPEC_BUNDLE_HASH) + ",\n"
        "        spec_bundle_parts=" + repr(SPEC_BUNDLE_PARTS) + ",\n"
        "        gate_versions=" + repr(GATE_VERSIONS) + ",\n"
        "        assets=[],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance-checker.check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None}\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n",
    )

    # spec-bundle-assembler
    write(
        gen / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        log_line
        + "class SpecBundle:\n"
        "    _FIELDS = ('component_id', 'spec_bundle_hash', 'spec', 'interface', 'constraints',\n"
        "               'dependency_interfaces', 'dependency_context', 'dependency_usage', 'vars',\n"
        "               'glossary', 'hint_code', 'spec_bundle_parts')\n"
        "\n"
        "    def __init__(self, **kwargs):\n"
        "        for name in self._FIELDS:\n"
        "            setattr(self, name, kwargs.get(name))\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        if key in self._FIELDS:\n"
        "            return getattr(self, key)\n"
        "        raise KeyError(key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key) if key in self._FIELDS else default\n"
        "\n"
        "    def keys(self):\n"
        "        return list(self._FIELDS)\n"
        "\n"
        "    def __iter__(self):\n"
        "        return iter(self._FIELDS)\n"
        "\n"
        "    def __len__(self):\n"
        "        return len(self._FIELDS)\n"
        "\n"
        "    def __contains__(self, key):\n"
        "        return key in self._FIELDS\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec-bundle-assembler.assemble')\n"
        "    return SpecBundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=" + repr(SPEC_BUNDLE_HASH) + ",\n"
        "        spec='# Greet\\n\\nR-GREET-001: greet(name) MUST return the text Hello, <name>!.',\n"
        "        interface='One module file, greet.py.\\n\\ngreet(name: str) -> str',\n"
        "        constraints='Standard library only.',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='- Greeting - a short salutation.',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts=" + repr(SPEC_BUNDLE_PARTS) + ",\n"
        "    )\n",
    )

    # surface-checker
    write(
        gen / "surface-checker" / "surface_checker.py",
        log_line
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('surface-checker.check_surface')\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    # verifier-orchestrator: really imports and runs the generated code
    write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        "import os\n"
        "import subprocess\n"
        "import sys\n"
        "from pathlib import Path\n"
        + log_line
        + "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier-orchestrator.verify')\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    code_dir = Path(repo_root) / 'gen' / slug\n"
        "    env = dict(os.environ)\n"
        "    env['PYTHONPATH'] = str(code_dir)\n"
        "    env.pop('PYTHONDONTWRITEBYTECODE', None)\n"
        "    proc = subprocess.run(\n"
        "        [sys.executable, '-c', 'import greet; print(greet.greet(\"Ada\"))'],\n"
        "        cwd=str(code_dir), env=env, capture_output=True, text=True, timeout=120)\n"
        "    ok = proc.returncode == 0 and proc.stdout.strip() == 'Hello, Ada!'\n"
        "    result = 'pass' if ok else 'fail'\n"
        "    criterion = {'id': 'AC-GREET-001', 'covers': 'R-GREET-001',\n"
        "                 'kind': 'generated-test', 'result': result}\n"
        "    if not ok:\n"
        "        criterion['failure_origin'] = 'implementation'\n"
        "        criterion['failure_detail'] = {'message': proc.stdout + proc.stderr,\n"
        "                                       'expected': 'Hello, Ada!', 'actual': proc.stdout.strip()}\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [criterion],\n"
        "        'requirement_results': {'R-GREET-001': result},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0 if ok else None,\n"
        "        'mutation_error': None,\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': result,\n"
        "    }\n",
    )

    # license-scanner
    write(
        gen / "license-scanner" / "license_scanner.py",
        log_line
        + "def gate_version(repo_root):\n"
        "    return 'license_scanner@4.0.3+9f2c41ab07de'\n"
        "\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license-scanner.scan')\n"
        "    return {'component_id': component_id, 'gate_version': gate_version(repo_root),\n"
        "            'similarity_score': 0.0, 'blocked': False, 'matches': []}\n",
    )

    # secret-scanner
    write(
        gen / "secret-scanner" / "secret_scanner.py",
        log_line
        + "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('secret-scanner.scan')\n"
        "    return {'scope': 'repo', 'gate_version': gate_version(repo_root),\n"
        "            'flagged': False, 'matches': []}\n",
    )

    # provenance-tracker (attempt records live under .hotdocs/attempts/)
    write(
        gen / "provenance-tracker" / "provenance_tracker.py",
        "import json\n"
        "from pathlib import Path\n"
        + log_line
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance-tracker.write_attempt_record')\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    n = len(list(d.iterdir())) + 1\n"
        "    (d / (str(n) + '.json')).write_text(json.dumps({'spec_bundle_hash': spec_bundle_hash}))\n"
        "    return None\n",
    )

    # provenance-writer
    write(
        gen / "provenance-writer" / "provenance_writer.py",
        "import json\n"
        "from datetime import datetime, timezone\n"
        "from pathlib import Path\n"
        + log_line
        + "class MissingInputError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def _f(value, name):\n"
        "    if isinstance(value, dict):\n"
        "        return value.get(name)\n"
        "    return getattr(value, name, None)\n"
        "\n"
        "\n"
        "def _plain(value):\n"
        "    if value is None or isinstance(value, (dict, list, str, int, float, bool)):\n"
        "        return value\n"
        "    if hasattr(value, 'to_dict'):\n"
        "        return value.to_dict()\n"
        "    return dict(vars(value))\n"
        "\n"
        "\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance-writer.write_provenance')\n"
        "    gr = _f(inputs, 'generation_result')\n"
        "    vr = _f(inputs, 'verification_report')\n"
        "    if _f(gr, 'files') and vr is None:\n"
        "        raise MissingInputError('verification_report')\n"
        "    slug = component_id[len('comp-'):] if component_id.startswith('comp-') else component_id\n"
        "    manifest = {\n"
        "        'spec_bundle_hash': _f(gr, 'spec_bundle_hash'),\n"
        "        'spec_bundle_parts': _f(inputs, 'spec_bundle_parts'),\n"
        "        'model_pin': _f(gr, 'model'),\n"
        "        'prompt_version': _f(gr, 'prompt_version'),\n"
        "        'retry_feedback': _f(gr, 'retry_feedback'),\n"
        "        'generation': {'mode': _f(gr, 'mode'),\n"
        "                       'generator_version': _f(inputs, 'gate_versions').get('generator'),\n"
        "                       'transcript_sha256': _f(gr, 'transcript_sha256'),\n"
        "                       'turns': _f(gr, 'turns'), 'tool_calls': _f(gr, 'tool_calls'),\n"
        "                       'isolation': _f(gr, 'isolation')},\n"
        "        'attempts': _f(inputs, 'attempts'),\n"
        "        'attempt_history': _f(inputs, 'attempt_history') or [],\n"
        "        'pipeline_version': 'v1',\n"
        "        'gate_versions': _f(inputs, 'gate_versions'),\n"
        "        'provenance_hit': bool(_f(inputs, 'provenance_hit')),\n"
        "        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),\n"
        "        'verification_run_id': 'run-1',\n"
        "        'verification_report': _plain(vr),\n"
        "        'license_scan': _plain(_f(inputs, 'license_scan_result')),\n"
        "        'secret_scan': _plain(_f(inputs, 'secret_scan_result')),\n"
        "        'assets': _f(vr, 'assets') or [],\n"
        "        'drivers': _f(vr, 'drivers') or [],\n"
        "    }\n"
        "    text = json.dumps(manifest, indent=2, sort_keys=True, default=str)\n"
        "    for base in ('gen', 'verification'):\n"
        "        p = Path(repo_root) / base / slug / '.provenance.json'\n"
        "        p.parent.mkdir(parents=True, exist_ok=True)\n"
        "        p.write_text(text, encoding='utf-8')\n"
        "\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    raise InvalidSealedInputError('not sealed in this fixture')\n",
    )

    # python asset-kind adapter (implicit `python` kind), always ready
    write(
        gen / "kind-python" / "kind_python.py",
        "import sys\n"
        + log_line
        + "KIND = 'python'\n"
        "GATE_VERSION = 'kind-python@1.0.0'\n"
        "\n"
        "\n"
        "class AssetError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '',\n"
        "            'versions': {'python': sys.version.split()[0], 'packages': 'sha256:' + '0' * 64},\n"
        "            'lockfile_sha256': None, 'interpreter': sys.executable}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(name, args):\n"
        "        raise AssetError('not used')\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n",
    )


def tree_files(directory):
    out = {}
    for p in directory.rglob("*"):
        rel = p.relative_to(directory)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            out[rel.as_posix()] = p
    return out


def test_cs_zero_edit_001_pipeline_merge_needs_no_human_edit(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake-calls.log"
    log_path.write_text("", encoding="utf-8")

    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    monkeypatch.chdir(repo_root)

    build_spec_corpus(repo_root)
    write_fakes(repo_root, log_path)

    gen_dir = repo_root / "gen" / SLUG
    assert not gen_dir.exists()

    model_calls = []

    def mock_backend(prompt, model, **params):
        model_calls.append(model)
        match = re.search(r"-----BEGIN FILE ([0-9a-f]{32}): ", prompt)
        assert match is not None, "generator prompt states no begin marker with a nonce"
        nonce = match.group(1)
        text = (
            "Here is the component.\n"
            + "-----BEGIN FILE " + nonce + ": greet.py-----\n"
            + GENERATED_CONTENT
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    # The pipeline alone: generation -> verification -> scans -> provenance.
    result = component_gate_runner.run_component_gates(
        COMPONENT_ID, repo_root, "claude-sonnet-5", llm_backend=mock_backend
    )

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert model_calls, "the generator never called the model"
    assert "verifier-orchestrator.verify" in calls
    assert "provenance-writer.write_provenance" in calls

    # Passes every gate.
    assert field(result, "blocked") is False
    assert field(result, "block_reason") is None
    assert field(result, "provenance_hit") is False
    assert field(field(result, "verification"), "overall") == "pass"
    assert field(field(result, "license_scan"), "blocked") is not True
    assert field(field(result, "secret_scan"), "flagged") is not True

    # gen/<component>/ holds only the files generation wrote plus the manifest,
    # each byte-for-byte as generation wrote it; __pycache__ is ignored.
    files = tree_files(gen_dir)
    assert set(files) == {"greet.py", ".provenance.json"}
    with open(files["greet.py"], "r", encoding="utf-8", newline="") as fh:
        assert fh.read() == GENERATED_CONTENT

    manifest = json.loads(files[".provenance.json"].read_text(encoding="utf-8"))
    assert manifest["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert manifest["provenance_hit"] is False
    assert manifest["verification_report"]["overall"] == "pass"
    assert (repo_root / "verification" / SLUG / ".provenance.json").is_file()