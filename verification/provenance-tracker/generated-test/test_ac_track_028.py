# hotdocs-criterion: sha256:a6325918277f4d7a320dcae5ab6e26afc58d19527fff6a4425b443e5a074f624
import json
from pathlib import Path

import provenance_tracker


_MISSING = object()

HEADER_1 = "# hotdocs-criterion: sha256:" + "1" * 64
HEADER_2 = "# hotdocs-criterion: sha256:" + "2" * 64

STALE_HASH_REASON = (
    "comp-foo: testing.md or a file on its Uses: line changed since the record"
    " \u2014 hotdocs generate comp-foo re-authors its stale tests"
)
STALE_TESTS_REASON = (
    "comp-foo: tests stale (AC-FOO-002) \u2014 hotdocs generate comp-foo re-authors them"
)
PREDATE_NOTE = (
    "1 records predate testing hashes; hotdocs generate --reverify-only --all-stale"
    " refreshes them without a model, and verify is faster after that"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_log(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


_V_SOURCE = (
    "def _v(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

_S_SOURCE = (
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
)

_L_SOURCE = (
    "def _l(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
)


def _provenance_checker_source():
    return (
        _V_SOURCE
        + _S_SOURCE
        + _L_SOURCE
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:new'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return _Key()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': _v(component_id),\n"
        "        'license_scan': _l(component_id),\n"
        "        'secret_scan': _s(),\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'sealed': False,\n"
        "        'reason': 'not_sealed',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'owners': None,\n"
        "        'source_hash': None,\n"
        "        'written_at': None,\n"
        "    }\n"
    )


def _assembler_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(component_id) + '\\t' + str(repo_root) + '\\n')\n"
        "    return {\n"
        "        'AC-FOO-001': '# hotdocs-criterion: sha256:' + '1' * 64,\n"
        "        'AC-FOO-002': '# hotdocs-criterion: sha256:' + '2' * 64,\n"
        "    }\n"
    )


def _verifier_source(log_path):
    return (
        _V_SOURCE
        + "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(component_id) + '\\t' + str(repo_root) + '\\t' + repr(mutate) + '\\n')\n"
        "    return _v(component_id)\n"
    )


def _secret_scanner_source(log_path):
    return (
        _S_SOURCE
        + "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return _s()\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    result = _s()\n"
        "    result['scope'] = 'precommit'\n"
        "    return result\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _build(tmp_path, testing_hash=_MISSING, testing_md=True, test_files=("001", "002")):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    repo_root.mkdir(parents=True, exist_ok=True)

    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    for n in ("001", "002"):
        _write(
            comp / "requirements" / ("R-FOO-" + n + ".md"),
            "# R-FOO-" + n + "\n\n**R-FOO-" + n + "** \u2014 Foo MUST do thing " + n + ".\n",
        )
        _write(
            comp / "acceptance" / ("AC-FOO-" + n + ".md"),
            "# AC-FOO-" + n + "\n\n"
            "Covers: R-FOO-" + n + "\n"
            "Kind: generated-test\n\n"
            "```gherkin\n"
            "Given foo\n"
            "When bar\n"
            "Then baz\n"
            "```\n",
        )
    if testing_md:
        _write(comp / "testing.md", "# Testing foo\n\nAny text.\n")

    manifest = {"indirect_code": {}}
    if testing_hash is not _MISSING:
        manifest["testing_hash"] = testing_hash
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))

    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    headers = {"001": HEADER_1, "002": HEADER_2}
    for n in test_files:
        _write(
            tests_dir / ("test_ac_foo_" + n + ".py"),
            headers[n] + "\n\ndef test_placeholder():\n    assert True\n",
        )

    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(),
    )
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _assembler_source(logs / "criterion_headers.log"),
    )
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(logs / "verify.log"),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(logs / "secret_scan.log"),
    )
    return repo_root, logs


def test_differing_testing_hash_is_not_ready_without_headers_or_verify(tmp_path):
    repo_root, logs = _build(tmp_path, testing_hash="sha256:old")
    report = provenance_tracker.check_readiness(repo_root)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [STALE_HASH_REASON]
    assert _read_log(logs / "criterion_headers.log") == []
    assert _read_log(logs / "verify.log") == []


def test_absent_testing_hash_with_matching_headers_is_ready_with_note(tmp_path):
    repo_root, logs = _build(tmp_path, testing_hash=_MISSING)
    report = provenance_tracker.check_readiness(repo_root)
    calls = _read_log(logs / "criterion_headers.log")
    assert len(calls) == 1
    assert calls[0].split("\t")[0] == "comp-foo"
    assert field(report, "ready") is True
    assert list(field(report, "notes")) == [PREDATE_NOTE]


def test_absent_testing_hash_with_missing_test_is_stale(tmp_path):
    repo_root, logs = _build(tmp_path, testing_hash=_MISSING, test_files=("001",))
    report = provenance_tracker.check_readiness(repo_root)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [STALE_TESTS_REASON]
    assert _read_log(logs / "verify.log") == []
    assert list(field(report, "notes")) == []


def test_equal_testing_hash_changes_nothing(tmp_path):
    repo_root, logs = _build(tmp_path, testing_hash="sha256:new")
    report = provenance_tracker.check_readiness(repo_root)
    assert _read_log(logs / "criterion_headers.log") == []
    assert field(report, "ready") is True


def test_absent_testing_hash_without_testing_md_changes_nothing(tmp_path):
    repo_root, logs = _build(tmp_path, testing_hash=_MISSING, testing_md=False)
    report = provenance_tracker.check_readiness(repo_root)
    assert _read_log(logs / "criterion_headers.log") == []
    assert field(report, "ready") is True