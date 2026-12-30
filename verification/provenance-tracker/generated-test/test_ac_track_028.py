# hotdocs-criterion: sha256:d00b7b17e5dca8134c49a73b42bf7842fe2c2b780d66543ed46608c8e7d7b4fc
"""AC-TRACK-028 (covers R-TRACK-023): check_readiness compares the committed
manifest's testing_hash with the ProvenanceKey's, and checks committed test
headers via spec-bundle-assembler's criterion_headers when the manifest
predates testing hashes."""

import json
from pathlib import Path

import provenance_tracker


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
    "1 records predate testing hashes; hotdocs generate --reverify-only refreshes"
    " them without a model, and verify is faster after that"
)

_MISSING = object()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_log(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line != ""]


def _provenance_checker_src():
    return (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:new'\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return _Key()\n"
        "\n"
        "\n"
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
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return {\n"
        "        'hit': True,\n"
        "        'reason': None,\n"
        "        'verification_report': _v(component_id),\n"
        "        'license_scan': {\n"
        "            'component_id': component_id,\n"
        "            'gate_version': 'ls@1',\n"
        "            'evaluated': False,\n"
        "            'reason': 'no-reference-corpus',\n"
        "            'similarity_score': None,\n"
        "            'block_threshold': None,\n"
        "            'blocked': False,\n"
        "            'matches': [],\n"
        "            'notified': False,\n"
        "            'notification_delivery_error': None,\n"
        "            'cache_hit': False,\n"
        "        },\n"
        "        'secret_scan': {\n"
        "            'scope': 'full',\n"
        "            'gate_version': 'ss@1',\n"
        "            'flagged': False,\n"
        "            'matches': [],\n"
        "            'allowed': [],\n"
        "            'digests': [],\n"
        "            'unused_allowlist_entries': [],\n"
        "            'notified': False,\n"
        "            'notification_delivery_error': None,\n"
        "            'cache_hit': False,\n"
        "        },\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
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


def _assembler_src(log_path):
    return (
        "def criterion_headers(component_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(str(component_id) + '\\n')\n"
        "    return {\n"
        "        'AC-FOO-001': '# hotdocs-criterion: sha256:' + '1' * 64,\n"
        "        'AC-FOO-002': '# hotdocs-criterion: sha256:' + '2' * 64,\n"
        "    }\n"
    )


def _verifier_src(log_path):
    return (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(str(component_id) + ' mutate=' + repr(mutate) + '\\n')\n"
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


def _secret_scanner_src(log_path):
    return (
        "def scan(repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )


def _build(tmp_path, manifest_testing_hash=_MISSING, testing_md=True, test_files=None):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    headers_log = logs / "criterion_headers.log"
    verify_log = logs / "verify.log"
    scan_log = logs / "scan.log"

    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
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
            "# AC-FOO-" + n + "\n"
            "\n"
            "Covers: R-FOO-" + n + "\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n"
            "Given a foo\n"
            "When it runs\n"
            "Then it works\n"
            "```\n",
        )
    if testing_md:
        _write(comp / "testing.md", "# Testing foo\n\nAny text.\n")

    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_src(),
    )
    _write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        _assembler_src(headers_log),
    )
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_src(verify_log),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_src(scan_log),
    )

    manifest = {"indirect_code": {}}
    if manifest_testing_hash is not _MISSING:
        manifest["testing_hash"] = manifest_testing_hash
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2) + "\n")

    for name, first_line in (test_files or {}).items():
        _write(
            repo_root / "verification" / "foo" / "generated-test" / name,
            first_line + "\n\n\ndef test_placeholder():\n    assert True\n",
        )

    return repo_root, headers_log, verify_log


def test_differing_testing_hash_is_not_ready_without_headers_or_verify(tmp_path):
    repo_root, headers_log, verify_log = _build(tmp_path, manifest_testing_hash="sha256:old")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [STALE_HASH_REASON]
    assert _read_log(headers_log) == []
    assert _read_log(verify_log) == []


def test_absent_testing_hash_with_matching_headers_is_ready_with_note(tmp_path):
    repo_root, headers_log, verify_log = _build(
        tmp_path,
        test_files={"test_ac_foo_001.py": HEADER_1, "test_ac_foo_002.py": HEADER_2},
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert _read_log(headers_log) == ["comp-foo"]
    assert field(report, "ready") is True
    assert list(field(report, "notes")) == [PREDATE_NOTE]


def test_absent_testing_hash_with_missing_test_is_stale(tmp_path):
    repo_root, headers_log, verify_log = _build(
        tmp_path,
        test_files={"test_ac_foo_001.py": HEADER_1},
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [STALE_TESTS_REASON]
    assert _read_log(verify_log) == []
    assert list(field(report, "notes")) == []


def test_equal_testing_hash_changes_nothing(tmp_path):
    repo_root, headers_log, verify_log = _build(tmp_path, manifest_testing_hash="sha256:new")

    report = provenance_tracker.check_readiness(repo_root)

    assert _read_log(headers_log) == []
    assert field(report, "ready") is True


def test_absent_testing_hash_without_testing_md_changes_nothing(tmp_path):
    repo_root, headers_log, verify_log = _build(tmp_path, testing_md=False)

    report = provenance_tracker.check_readiness(repo_root)

    assert _read_log(headers_log) == []
    assert field(report, "ready") is True