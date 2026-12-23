# hotdocs-criterion: sha256:dcaa501898733d1d667386a63cb7e4afd16bcbcbff5bd24510fb6e05b9fb8f04
import json
from pathlib import Path

import component_gate_runner


CONTRA = [{"criterion_id": "AC-FOO-001", "missing": "two vs three"}]
FORBIDDEN = {
    "assemble",
    "run_attempts",
    "verify",
    "license_scan",
    "secret_scan",
    "write_provenance",
}

HASH = "sha256:" + "a" * 64

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

MISS = {
    "hit": False,
    "reason": "no manifest",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
}

SPEC_BUNDLE = {
    "component_id": "comp-foo",
    "spec_bundle_hash": HASH,
    "spec": "spec",
    "interface": "interface",
    "constraints": "",
    "dependency_interfaces": {},
    "dependency_context": {},
    "dependency_usage": {},
    "vars": {},
    "glossary": "",
    "hint_code": None,
    "spec_bundle_parts": SPEC_BUNDLE_PARTS,
}

VREPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "interface_drift_findings": [],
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

GEN_RESULT = {
    "component_id": "comp-foo",
    "spec_bundle_hash": HASH,
    "model": "m",
    "prompt_version": "v1",
    "cache_hit": False,
    "files": {"foo.py": "X = 1\n"},
    "model_call_error": None,
    "refused": None,
    "retry_feedback": None,
    "mode": "single",
    "transcript_sha256": None,
    "turns": 1,
    "tool_calls": 0,
    "isolation": None,
}

LOOP_RESULT = {
    "passed": True,
    "stop_reason": "passed",
    "attempts": [
        {
            "number": 1,
            "outcome": "passed",
            "retry_feedback": [],
            "error_category": None,
            "surface_ok": True,
            "overall": "pass",
            "failed_requirements": [],
            "transcript_sha256": None,
            "reauthored_tests": [],
        }
    ],
    "generation_result": GEN_RESULT,
    "verification_report": VREPORT,
    "surface_report": {"ok": True, "findings": []},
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
    "gate_version": "secret_scanner@0.0.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

ATTEMPT_RECORD = {
    "attempt_id": "2026-01-01T00:00:00Z-aaaaaa",
    "component_id": "comp-foo",
    "timestamp": "2026-01-01T00:00:00Z",
    "spec_bundle_hash": HASH,
    "generation": GEN_RESULT,
    "verification": VREPORT,
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _header(log):
    return (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def _log(fn, args=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': fn, 'args': args}) + '\\n')\n"
        "\n"
    )


def _write(repo, slug, body, log):
    d = repo / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(_header(log) + body)


def _build(repo, log, contradictions_mode):
    repo.mkdir(parents=True, exist_ok=True)

    comp = repo / "specs" / "components" / "foo"
    (comp / "requirements").mkdir(parents=True, exist_ok=True)
    (comp / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo does foo.\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** — foo MUST return 1.\n"
    )
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given nothing\n"
        "When foo is called\n"
        "Then it returns 1\n"
        "```\n"
    )

    _write(
        repo,
        "provenance-checker",
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "    def __getitem__(self, name):\n"
        "        return getattr(self, name)\n"
        "    def get(self, name, default=None):\n"
        "        return getattr(self, name, default)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', [component_id])\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', [component_id])\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', [component_id])\n"
        "    return " + repr(MISS) + "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', [component_id])\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
        log,
    )

    _write(
        repo,
        "spec-bundle-assembler",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', [component_id])\n"
        "    return " + repr(SPEC_BUNDLE) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', [component_id, criterion_id])\n"
        "    return {}\n",
        log,
    )

    _write(
        repo,
        "generation-loop",
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', [component_id, model])\n"
        "    return " + repr(LOOP_RESULT) + "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', [model])\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
        log,
    )

    _write(
        repo,
        "provenance-tracker",
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', [component_id])\n"
        "    return " + repr(ATTEMPT_RECORD) + "\n",
        log,
    )

    _write(
        repo,
        "verifier-orchestrator",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', [component_id])\n"
        "    return " + repr(VREPORT) + "\n",
        log,
    )

    _write(
        repo,
        "license-scanner",
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', [component_id])\n"
        "    return " + repr(LICENSE) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE["gate_version"]) + "\n",
        log,
    )

    _write(
        repo,
        "secret-scanner",
        "def scan(repo_root):\n"
        "    _log('secret_scan', None)\n"
        "    return " + repr(SECRET) + "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET["gate_version"]) + "\n",
        log,
    )

    _write(
        repo,
        "provenance-writer",
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', [component_id])\n"
        "    return None\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', [component_id])\n"
        "    return None\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', [component_id])\n"
        "    return {}\n",
        log,
    )

    if contradictions_mode == "raise":
        oc_body = "    raise RuntimeError('x')\n"
    else:
        oc_body = "    return " + repr(CONTRA) + "\n"
    _write(
        repo,
        "spec-reviewer",
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', [component_id, str(repo_root)])\n"
        + oc_body,
        log,
    )


def _calls(log):
    if not Path(log).exists():
        return []
    out = []
    for line in Path(log).read_text().splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _names(log):
    return [c["fn"] for c in _calls(log)]


def test_contradiction_blocks_before_any_other_call(tmp_path):
    repo = tmp_path / "repo"
    log = tmp_path / "calls.log"
    _build(repo, log, "return")

    result = component_gate_runner.run_component_gates("comp-foo", repo, "m")

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "spec_contradiction"
    assert field(result, "contradictions") == CONTRA

    names = _names(log)
    assert "open_contradictions" in names
    oc = [c for c in _calls(log) if c["fn"] == "open_contradictions"]
    assert oc[0]["args"][0] == "comp-foo"
    for name in FORBIDDEN:
        assert name not in names, name + " was called: " + repr(names)


def test_main_reports_contradiction_and_exits_1(tmp_path, capsys):
    repo = tmp_path / "repo"
    log = tmp_path / "calls.log"
    _build(repo, log, "return")

    code = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root", str(repo)]
    )
    captured = capsys.readouterr()
    text = captured.out + captured.err

    assert code == 1
    assert "spec_contradiction" in text
    assert "AC-FOO-001: contradiction: two vs three" in text

    names = _names(log)
    for name in FORBIDDEN:
        assert name not in names, name + " was called: " + repr(names)


def test_allow_gaps_goes_on_with_contradictions(tmp_path):
    repo = tmp_path / "repo"
    log = tmp_path / "calls.log"
    _build(repo, log, "return")

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo, "m", allow_gaps=True
    )

    names = _names(log)
    assert names.count("run_attempts") == 1, repr(names)
    assert field(result, "contradictions") == CONTRA


def test_raising_open_contradictions_goes_on_with_empty_list(tmp_path):
    repo = tmp_path / "repo"
    log = tmp_path / "calls.log"
    _build(repo, log, "raise")

    result = component_gate_runner.run_component_gates("comp-foo", repo, "m")

    names = _names(log)
    assert "open_contradictions" in names
    assert names.count("run_attempts") == 1, repr(names)
    assert field(result, "contradictions") == []