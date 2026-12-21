# hotdocs-criterion: sha256:2683d158eeef9b252e50955b81bd990441520abcb5789c42daa92407e0f4a4bf
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root), check=True, capture_output=True,
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _secret_scan(flagged, matches):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _verification_report(component_id):
    return {
        "component_id": component_id,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _component_result(component_id, stored_secret_scan):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id),
        "license_scan": {"blocked": False, "findings": []},
        "secret_scan": stored_secret_scan,
        "environment_changes": [],
    }


def _verify_report(components, secret_scan):
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": components,
        "capabilities": {},
        "secret_scan": secret_scan,
        "not_ready_reasons": [],
    }


def _make_repo(tmp_path, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _git(repo_root, "init")
    _git(repo_root, "symbolic-ref", "HEAD", "refs/heads/main")

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n\n"
        "# Foo\n\nA fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do the foo thing.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen foo runs\nThen foo happens\n```\n",
    )

    source = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", source)

    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root


def _build(repo_root):
    packet = review_packet_builder.build_review_packet(["comp-foo", "R-FOO-001"], repo_root)
    assert has_field(packet, "compliance_flags")
    return field(packet, "compliance_flags")


def _entry_pairs(entries):
    return [(field(e, "component_id"), field(e, "result")) for e in entries]


def test_clean_scans_give_explicit_empty_sections(tmp_path):
    report = _verify_report(
        {"comp-foo": _component_result("comp-foo", _secret_scan(False, []))},
        _secret_scan(False, []),
    )
    repo_root = _make_repo(tmp_path, report)

    flags = _build(repo_root)

    assert flags is not None
    assert has_field(flags, "license_scan")
    assert has_field(flags, "secret_scan")
    assert list(field(flags, "license_scan")) == []
    assert list(field(flags, "secret_scan")) == []


def test_component_stored_secret_scan_is_never_read(tmp_path):
    stored = _secret_scan(
        True,
        [{"rule_id": "AWS Access Key", "risk_tier": "high", "file": "gen/foo/config.py", "line": 12}],
    )
    report = _verify_report(
        {"comp-foo": _component_result("comp-foo", stored)},
        _secret_scan(False, []),
    )
    repo_root = _make_repo(tmp_path, report)

    flags = _build(repo_root)

    assert has_field(flags, "secret_scan")
    assert list(field(flags, "secret_scan")) == []


def test_flagged_repository_scan_is_one_entry_with_null_component(tmp_path):
    scan = _secret_scan(
        True,
        [{"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}],
    )
    report = _verify_report(
        {"comp-foo": _component_result("comp-foo", _secret_scan(False, []))},
        scan,
    )
    repo_root = _make_repo(tmp_path, report)

    flags = _build(repo_root)

    entries = list(field(flags, "secret_scan"))
    assert len(entries) == 1
    assert _entry_pairs(entries) == [(None, scan)]
    if isinstance(entries[0], dict):
        assert entries[0] == {"component_id": None, "result": scan}