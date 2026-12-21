# hotdocs-criterion: sha256:fbf2f4d07dcc7a48053ed13fe0946fe51801ffd1aa1a6b895bf06bd7649e65da
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(repo_root, *args):
    subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


VERIFICATION_REPORT = {
    "component_id": "comp-foo",
    "criteria": [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
    ],
    "requirement_results": {"R-FOO-001": "pass"},
    "interface_drift": False,
    "mutation_score": 1.0,
    "mutation_error": None,
    "mutation_threshold": 0.8,
    "mutation_mutants": 4,
    "mutation_killed": 4,
    "mutation_survivors": [],
    "assets": [
        {
            "kind": "python",
            "path": ".",
            "definition_sha256": None,
            "adapter_sha256": "sha256:" + "a" * 64,
            "versions": {"python": "3.12.4"},
            "lockfile_sha256": None,
        }
    ],
    "drivers": [],
    "overall": "pass",
}

LICENSE_SCAN = {
    "gate_version": "license_scanner@4.0.0",
    "blocked": True,
    "findings": [
        {"file": "gen/foo/foo.py", "license": "GPL-3.0", "similarity": 0.97}
    ],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

COMPONENT_SECRET_SCAN = {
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

SECRET_MATCH = {
    "rule_id": "AWS Access Key",
    "risk_tier": "high",
    "file": "gen/foo/config.py",
    "line": 12,
}

TOP_SECRET_SCAN = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": True,
    "matches": [SECRET_MATCH],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

CAPABILITY_SCENARIO_REPORT = {
    "P-ZERO-EDIT": {"overall": "pass", "scenarios": []}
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
            "secret_scan": COMPONENT_SECRET_SCAN,
            "environment_changes": [],
        }
    },
    "capabilities": {
        "P-ZERO-EDIT": {
            "hit": True,
            "capability_scenario_report": CAPABILITY_SCENARIO_REPORT,
        }
    },
    "secret_scan": TOP_SECRET_SCAN,
    "not_ready_reasons": ["secret scan flagged: AWS Access Key in gen/foo/config.py:12"],
}


def _tracker_source(log_path):
    return (
        "import copy\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(VERIFY_REPORT) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, **kwargs):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return copy.deepcopy(_REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )


def _forbidden_source(module_name, log_path):
    return (
        "_LOG = " + repr(str(log_path)) + "\n"
        "_NAME = " + repr(module_name) + "\n"
        "\n"
        "\n"
        "def __getattr__(attr):\n"
        "    if attr.startswith('__'):\n"
        "        raise AttributeError(attr)\n"
        "\n"
        "    def _called(*args, **kwargs):\n"
        "        with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(_NAME + '.' + attr + '\\n')\n"
        "        raise RuntimeError('live call into ' + _NAME + '.' + attr + ' is forbidden')\n"
        "\n"
        "    return _called\n"
    )


def _build_fixture(repo_root, tracker_log, forbidden_log):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "depends_on: []\n"
        "realizes: [P-ZERO-EDIT]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST return a value.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it returns a value\n```\n",
    )
    _write(
        repo_root / "specs" / "capabilities" / "P-ZERO-EDIT.md",
        "---\n"
        "id: P-ZERO-EDIT\n"
        "title: Zero edit\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "---\n"
        "\n"
        "# P-ZERO-EDIT\n"
        "\n"
        "A fixture capability.\n",
    )
    _write(repo_root / "gen" / "foo" / "config.py", "VALUE = 1\n")

    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        _tracker_source(tracker_log),
    )
    for slug in (
        "verifier-orchestrator",
        "license-scanner",
        "secret-scanner",
        "capability-scenario-verifier",
        "provenance-checker",
    ):
        module_name = slug.replace("-", "_")
        _write(
            repo_root / "gen" / slug / (module_name + ".py"),
            _forbidden_source(module_name, forbidden_log),
        )

    _git(repo_root, "init", "-q")
    _git(repo_root, "config", "user.email", "test@example.invalid")
    _git(repo_root, "config", "user.name", "Test")
    _git(repo_root, "config", "commit.gpgsign", "false")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "fixture")


def test_ac_packet_011_all_upstream_fields_come_from_verify_report(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    tracker_log = logs / "tracker.log"
    forbidden_log = logs / "forbidden.log"
    tracker_log.write_text("", encoding="utf-8")
    forbidden_log.write_text("", encoding="utf-8")

    _build_fixture(repo_root, tracker_log, forbidden_log)

    packet = review_packet_builder.build_review_packet(
        ["comp-foo", "R-FOO-001"], repo_root
    )

    # The stand-in check_readiness was the source.
    tracker_calls = [l for l in tracker_log.read_text(encoding="utf-8").splitlines() if l]
    assert len(tracker_calls) >= 1, "check_readiness was never called"

    # No live call into any of the upstream components.
    forbidden_calls = [l for l in forbidden_log.read_text(encoding="utf-8").splitlines() if l]
    assert forbidden_calls == [], "unexpected live calls: " + repr(forbidden_calls)

    # verification_results
    verification_results = field(packet, "verification_results")
    assert "comp-foo" in verification_results
    assert verification_results["comp-foo"] == VERIFICATION_REPORT

    # compliance_flags
    compliance_flags = field(packet, "compliance_flags")
    license_entries = field(compliance_flags, "license_scan")
    assert any(
        field(e, "component_id") == "comp-foo" and field(e, "result") == LICENSE_SCAN
        for e in license_entries
    ), "license scan not taken from VerifyReport: " + repr(license_entries)

    secret_entries = field(compliance_flags, "secret_scan")
    assert len(secret_entries) >= 1, "flagged top-level secret_scan not reported"
    found_match = False
    for e in secret_entries:
        result = field(e, "result")
        if result is None:
            continue
        if field(result, "flagged") is True and SECRET_MATCH in list(field(result, "matches")):
            found_match = True
    assert found_match, "secret scan not taken from VerifyReport: " + repr(secret_entries)

    # provenance_hit_status
    hit_status = field(packet, "provenance_hit_status")
    assert hit_status["comp-foo"] is True

    # capability_scenarios
    capability_scenarios = field(packet, "capability_scenarios")
    assert "P-ZERO-EDIT" in capability_scenarios
    assert capability_scenarios["P-ZERO-EDIT"] == CAPABILITY_SCENARIO_REPORT