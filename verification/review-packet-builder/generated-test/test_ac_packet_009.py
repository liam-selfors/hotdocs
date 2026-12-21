# hotdocs-criterion: sha256:34c0177b26c857b92ef07f7bcde0e89518562e3386a087a1a187427d0f63960d
import shutil
import subprocess
from pathlib import Path

import pytest

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _isolate_git_env(monkeypatch, repo_root):
    # Make sure no enclosing git repository (or env override) is ever found
    # from repo_root, so "not a git repository" really means that.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(Path(repo_root).resolve().parent))


def _write_fixture_corpus(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do the thing.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen the thing happens\n```\n",
    )


def _verification_report():
    return {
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
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _clean_secret_scan():
    return {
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


def _flagged_secret_scan():
    scan = _clean_secret_scan()
    scan["flagged"] = True
    scan["matches"] = [
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3},
    ]
    return scan


def _clean_license_scan():
    return {
        "blocked": False,
        "gate_version": "license_scanner@1.0.0",
        "findings": [],
    }


def _verify_report(top_secret_scan):
    ready = not top_secret_scan["flagged"]
    reasons = [] if ready else ["secret scan flagged: a/b.py:3"]
    return {
        "scope": "blast-radius",
        "ready": ready,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": _clean_license_scan(),
                "secret_scan": _clean_secret_scan(),
                "environment_changes": [],
            },
        },
        "capabilities": {},
        "secret_scan": top_secret_scan,
        "not_ready_reasons": reasons,
    }


def _write_fake_tracker(repo_root, report, log_path):
    source = (
        "import os\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return _REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-C", str(repo_root)] + list(args),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _git_init(repo_root):
    _git(repo_root, "init", "-q")


def _git_commit_all(repo_root):
    _git(repo_root, "add", "-A")
    _git(
        repo_root,
        "-c", "user.name=Test",
        "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false",
        "commit", "-q", "-m", "fixture",
    )


def _assert_empty_exemptions(packet):
    exemption_changes = field(packet, "exemption_changes")
    if not exemption_changes:
        return
    assert list(field(exemption_changes, "sealed")) == []
    assert list(field(exemption_changes, "pinned_overrides")) == []


def _assert_fake_ran(log_path):
    assert log_path.is_file(), "provenance-tracker fake was never called"
    assert "check_readiness" in log_path.read_text(encoding="utf-8")


CHANGED = ["comp-foo", "R-FOO-001", "AC-FOO-001"]


def test_clean_merge_still_produces_packet(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _isolate_git_env(monkeypatch, repo_root)
    log_path = tmp_path / "tracker.log"
    _write_fixture_corpus(repo_root)
    _write_fake_tracker(repo_root, _verify_report(_clean_secret_scan()), log_path)
    _git_init(repo_root)
    _git_commit_all(repo_root)

    packet = review_packet_builder.build_review_packet(list(CHANGED), repo_root)

    assert packet is not None
    _assert_fake_ran(log_path)
    assert list(field(packet, "changed_requirements")) == ["R-FOO-001"]
    assert list(field(packet, "regenerated_components")) == ["comp-foo"]
    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    assert list(field(flags, "secret_scan")) == []
    hit_status = field(packet, "provenance_hit_status")
    assert dict(hit_status) == {"comp-foo": True}


def test_zero_commit_repo_still_produces_packet(tmp_path, monkeypatch):
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _isolate_git_env(monkeypatch, repo_root)
    log_path = tmp_path / "tracker.log"
    _write_fixture_corpus(repo_root)
    _write_fake_tracker(repo_root, _verify_report(_clean_secret_scan()), log_path)
    _git_init(repo_root)

    packet = review_packet_builder.build_review_packet(list(CHANGED), repo_root)

    assert packet is not None
    _assert_fake_ran(log_path)
    assert not field(packet, "spec_diff")
    _assert_empty_exemptions(packet)
    assert list(field(packet, "changed_requirements")) == ["R-FOO-001"]


def test_non_git_repo_root_still_produces_full_packet(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _isolate_git_env(monkeypatch, repo_root)
    log_path = tmp_path / "tracker.log"
    _write_fixture_corpus(repo_root)
    _write_fake_tracker(repo_root, _verify_report(_flagged_secret_scan()), log_path)
    assert not (repo_root / ".git").exists()

    packet = review_packet_builder.build_review_packet(list(CHANGED), repo_root)

    assert packet is not None
    _assert_fake_ran(log_path)

    # git-derived fields are empty rather than raising
    assert not field(packet, "spec_diff")
    _assert_empty_exemptions(packet)

    # provenance-tracker-derived fields are populated correctly
    assert list(field(packet, "changed_requirements")) == ["R-FOO-001"]
    assert list(field(packet, "regenerated_components")) == ["comp-foo"]

    verification_results = field(packet, "verification_results")
    assert set(verification_results.keys()) == {"comp-foo"}
    foo_report = verification_results["comp-foo"]
    assert field(foo_report, "component_id") == "comp-foo"
    assert field(foo_report, "overall") == "pass"
    assert dict(field(foo_report, "requirement_results")) == {"R-FOO-001": "pass"}

    assert dict(field(packet, "provenance_hit_status")) == {"comp-foo": True}

    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    secret_entries = list(field(flags, "secret_scan"))
    assert len(secret_entries) == 1
    entry = secret_entries[0]
    assert field(entry, "component_id") is None
    result = field(entry, "result")
    assert field(result, "flagged") is True
    matches = list(field(result, "matches"))
    assert len(matches) == 1
    assert field(matches[0], "file") == "a/b.py"
    assert field(matches[0], "line") == 3
    assert field(matches[0], "rule_id") == "AWS Access Key"

    assert dict(field(packet, "capability_scenarios")) == {}