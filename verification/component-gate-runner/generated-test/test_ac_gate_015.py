# hotdocs-criterion: sha256:a0d127fc0d6aa6e6c5c203e0c1bfe1c5473b8869872ff6a5f009dc2cea24f6ac
import json
from pathlib import Path

import component_gate_runner


CONTRADICTIONS = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': name}) + '\\n')\n"
        "\n"
    )


VR = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "mutation_score": 0.9,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 10,
    "mutation_killed": 9,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "pass",
}

GEN = {
    "component_id": "comp-foo",
    "spec_bundle_hash": "sha256:abc",
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LICENSE = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
    "evaluated": False,
    "reason": "no-reference-corpus",
    "similarity_score": None,
    "block_threshold": None,
    "blocked": False,
    "matches": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

SECRET = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

LOOP = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [
        {"number": 1, "outcome": "passed", "retry_feedback": [],
         "error_category": None, "surface_ok": True, "overall": "pass",
         "failed_requirements": [], "transcript_sha256": None,
         "reauthored_tests": []}
    ],
    "generation_result": GEN,
    "verification_report": VR,
    "surface_report": {"ok": True, "findings": []},
}


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source)


def make_repo(tmp_path, name, reviewer_raises=False):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log = repo_root.parent / (name + "-calls.log")
    h = _header(log)

    _write(repo_root, "provenance-checker", h +
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:abc'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'compiler': 'c@1', 'generated_test': 'g@1', 'verifier': 'v@1',\n"
        "                              'license_scanner': 'l@1', 'secret_scanner': 's@1', 'generator': 'gen@1+v1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('provenance-checker.current_sealed_key')\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('provenance-checker.current_provenance_key')\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('provenance-checker.check_provenance')\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('provenance-checker.check_sealed_provenance')\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n"
    )

    if reviewer_raises:
        body = "    raise RuntimeError('x')\n"
    else:
        body = "    return " + repr(CONTRADICTIONS) + "\n"
    _write(repo_root, "spec-reviewer", h +
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('spec-reviewer.open_contradictions')\n"
        + body
    )

    _write(repo_root, "spec-bundle-assembler", h +
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('spec-bundle-assembler.assemble')\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:abc', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('spec-bundle-assembler.assemble_criterion')\n"
        "    return {}\n"
    )

    _write(repo_root, "generation-loop", h +
        "LOOP = " + repr(LOOP) + "\n"
        "RETRIED_CATEGORIES = ()\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('generation-loop.run_attempts')\n"
        "    return LOOP\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('generation-loop.make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
    )

    _write(repo_root, "provenance-tracker", h +
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('provenance-tracker.write_attempt_record')\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
    )

    _write(repo_root, "verifier-orchestrator", h +
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "VR = " + repr(VR) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verifier-orchestrator.verify')\n"
        "    return VR\n"
    )

    _write(repo_root, "license-scanner", h +
        "RESULT = " + repr(LICENSE) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('license-scanner.scan')\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    )

    _write(repo_root, "secret-scanner", h +
        "RESULT = " + repr(SECRET) + "\n"
        "def scan(repo_root):\n"
        "    _log('secret-scanner.scan')\n"
        "    return RESULT\n"
        "def gate_version(repo_root):\n"
        "    return RESULT['gate_version']\n"
    )

    _write(repo_root, "provenance-writer", h +
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance-writer.write_provenance')\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('provenance-writer.write_sealed_provenance')\n"
        "    return None\n"
    )

    comp = repo_root / "specs" / "components" / "foo"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    return repo_root, log


def calls(log):
    if not Path(log).exists():
        return []
    return [json.loads(line)["fn"] for line in Path(log).read_text().splitlines() if line.strip()]


FORBIDDEN = [
    "spec-bundle-assembler.assemble",
    "generation-loop.run_attempts",
    "verifier-orchestrator.verify",
    "license-scanner.scan",
    "secret-scanner.scan",
    "provenance-writer.write_provenance",
]


def test_contradiction_blocks_run(tmp_path):
    repo_root, log = make_repo(tmp_path, "r1")
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRADICTIONS
    made = calls(log)
    assert "spec-reviewer.open_contradictions" in made
    for name in FORBIDDEN:
        assert name not in made, (name, made)


def test_main_reports_contradiction(tmp_path, capsys):
    repo_root, log = make_repo(tmp_path, "r2")
    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo_root)]
    )
    out = capsys.readouterr()
    text = out.out + out.err
    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text
    made = calls(log)
    for name in FORBIDDEN:
        assert name not in made, (name, made)


def test_allow_gaps_goes_on(tmp_path):
    repo_root, log = make_repo(tmp_path, "r3")
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, "m", allow_gaps=True
    )
    made = calls(log)
    assert made.count("generation-loop.run_attempts") == 1
    assert field(result, "contradictions") == CONTRADICTIONS


def test_reviewer_raising_goes_on(tmp_path):
    repo_root, log = make_repo(tmp_path, "r4", reviewer_raises=True)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    made = calls(log)
    assert made.count("generation-loop.run_attempts") == 1
    assert field(result, "contradictions") == []