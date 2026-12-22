# hotdocs-criterion: sha256:1052e988b224ee8636890afe0f1dc28904c868ebca36c2c37df4a10cc519058d
"""AC-PACKET-004: verification_results shows each criterion result
individually, not only an aggregate pass/fail (R-PACKET-004)."""

import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(repo_root, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=Test",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {
            "id": "AC-FOO-001",
            "covers": "R-FOO-001",
            "kind": "compiled",
            "result": "pass",
        },
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-002",
            "kind": "compiled",
            "result": "fail",
            "failure_detail": {
                "message": "result.foo equals 5 failed",
                "expected": 5,
                "actual": 3,
            },
            "failure_origin": "implementation",
        },
    ],
    "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "fail"},
    "interface_drift": False,
    "interface_drift_findings": [],
    "mutation_score": None,
    "mutation_error": None,
    "mutation_threshold": None,
    "mutation_mutants": None,
    "mutation_killed": None,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "fail",
}

SECRET_SCAN = {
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

LICENSE_SCAN = {
    "gate_version": "license_scanner@1.0.0",
    "blocked": False,
    "findings": [],
    "cache_hit": False,
}

VERIFY_REPORT = {
    "scope": "blast-radius",
    "ready": False,
    "components": {
        "comp-foo": {
            "hit": True,
            "reason": None,
            "verification_report": VERIFICATION_REPORT,
            "license_scan": LICENSE_SCAN,
            "secret_scan": SECRET_SCAN,
            "environment_changes": [],
        }
    },
    "capabilities": {},
    "secret_scan": SECRET_SCAN,
    "not_ready_reasons": [
        "comp-foo: verification overall is fail (R-FOO-002 failed)"
    ],
}


def _build_fixture(repo_root, log_path):
    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do the first thing.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — Foo MUST do the second thing.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen the first thing happens\n```\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen the second thing happens\n```\n",
    )
    _write(repo_root / "legacy" / "foo" / "foo.py", "VALUE = 1\n")

    stand_in = (
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False,\n"
        "                    rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return " + repr(VERIFY_REPORT) + "\n"
        "\n"
        "\n"
        "def write_attempt_record(component_id, generation_result,\n"
        "                         verification_report, spec_bundle_hash,\n"
        "                         repo_root):\n"
        "    _log('write_attempt_record')\n"
        "    return {\n"
        "        'attempt_id': '2026-01-01T00:00:00Z-000000',\n"
        "        'component_id': component_id,\n"
        "        'timestamp': '2026-01-01T00:00:00Z',\n"
        "        'spec_bundle_hash': spec_bundle_hash,\n"
        "        'generation': {},\n"
        "        'verification': None,\n"
        "    }\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
    )
    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        stand_in,
    )

    _git(repo_root, "init", "-q")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "fixture")


def _criteria_by_id(report):
    criteria = field(report, "criteria")
    out = {}
    for c in criteria:
        out[field(c, "id")] = c
    return out


def test_ac_packet_004_verification_results_individual(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "stand_in_calls.log"
    _build_fixture(repo_root, log_path)

    packet = review_packet_builder.build_review_packet(
        ["comp-foo", "R-FOO-001", "R-FOO-002"], repo_root
    )

    # The provenance-tracker stand-in was actually consulted.
    assert log_path.is_file(), "provenance-tracker stand-in never ran"
    assert "check_readiness" in log_path.read_text(encoding="utf-8").splitlines()

    results = field(packet, "verification_results")
    if isinstance(results, dict):
        assert "comp-foo" in results, results
        report = results["comp-foo"]
    else:
        report = getattr(results, "comp-foo")

    # Not merely an aggregate verdict: the per-criterion breakdown is present.
    assert not isinstance(report, str), (
        "verification_results holds only an aggregate verdict: " + repr(report)
    )
    assert has_field(report, "criteria"), (
        "verification_results entry lacks per-criterion results: " + repr(report)
    )

    by_id = _criteria_by_id(report)
    assert "AC-FOO-001" in by_id, by_id
    assert "AC-FOO-002" in by_id, by_id
    assert field(by_id["AC-FOO-001"], "result") == "pass"
    assert field(by_id["AC-FOO-002"], "result") == "fail"
    assert field(by_id["AC-FOO-001"], "covers") == "R-FOO-001"
    assert field(by_id["AC-FOO-002"], "covers") == "R-FOO-002"

    # Per-requirement breakdown is also preserved individually.
    req = field(report, "requirement_results")
    assert req["R-FOO-001"] == "pass"
    assert req["R-FOO-002"] == "fail"