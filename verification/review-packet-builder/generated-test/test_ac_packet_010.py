# hotdocs-criterion: sha256:839146310d1de30d815802605b40b50831bc31d059c6f455da41d695edf76668
import dataclasses
import json
import subprocess
from pathlib import Path

import review_packet_builder


OLD_MARKER = "ZQXOLDGENTOKEN7731"
NEW_MARKER = "ZQXNEWGENTOKEN4482"
WT_MARKER = "ZQXWTGENTOKEN9015"
ALL_MARKERS = [OLD_MARKER, NEW_MARKER, WT_MARKER]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(repo_root), check=True, capture_output=True, text=True,
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generated_code(marker, variant, n):
    lines = ["# generated code for comp-foo (" + variant + ")", ""]
    for i in range(n):
        lines.append("def " + marker.lower() + "_func_" + str(i) + "(x):")
        lines.append("    " + repr(marker + "_" + variant + "_" + str(i)))
        lines.append("    return x * " + str(i + 1) + " + " + str(i * 7 % 13))
        lines.append("")
    return "\n".join(lines) + "\n"


def _verify_report():
    verification_report = {
        "component_id": "comp-foo",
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
    secret_scan = {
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
    license_scan = {
        "blocked": False,
        "matches": [],
        "gate_version": "license_scanner@1.0.0",
        "cache_hit": False,
    }
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report,
                "license_scan": license_scan,
                "secret_scan": secret_scan,
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": secret_scan,
        "not_ready_reasons": [],
    }


def _stand_in_source():
    return (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return " + repr(_verify_report()) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )


def _component_md():
    return (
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
        "## Purpose\n"
        "\n"
        "Foo does foo things.\n"
    )


def _requirement(text):
    return "# R-FOO-001\n\n**R-FOO-001** — " + text + "\n"


def _acceptance():
    return (
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: compiled\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it runs\n"
        "Then it returns foo\n"
        "```\n"
    )


def _build_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    _git(repo_root, "init")
    _git(repo_root, "symbolic-ref", "HEAD", "refs/heads/main")

    comp = repo_root / "specs" / "components" / "foo"
    _write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** — a foo.\n")
    _write(comp / "component.md", _component_md())
    _write(comp / "requirements" / "R-FOO-001.md",
           _requirement("The foo MUST return foo."))
    _write(comp / "acceptance" / "AC-FOO-001.md", _acceptance())
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    _write(repo_root / "legacy" / "foo" / "README.md", "legacy foo\n")
    _write(repo_root / "gen" / "foo" / "foo.py", _generated_code(OLD_MARKER, "old", 30))
    _write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
           _stand_in_source())
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")

    # Feature branch: spec change plus a substantial generated-code change.
    _git(repo_root, "checkout", "-b", "feature")
    _write(comp / "requirements" / "R-FOO-001.md",
           _requirement("The foo MUST return foo, and MUST log each call."))
    _write(repo_root / "gen" / "foo" / "foo.py", _generated_code(NEW_MARKER, "new", 60))
    _write(repo_root / "gen" / "foo" / "helpers.py", _generated_code(NEW_MARKER, "helpers", 20))
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "change foo")

    # Uncommitted working-tree change too, so every plausible diff base sees one.
    _write(comp / "requirements" / "R-FOO-001.md",
           _requirement("The foo MUST return foo, MUST log each call, and MUST be fast."))
    _write(repo_root / "gen" / "foo" / "foo.py", _generated_code(WT_MARKER, "wt", 45))


def _packet_text(packet):
    names = [
        "spec_diff", "changed_requirements", "regenerated_components",
        "verification_results", "compliance_flags", "provenance_hit_status",
        "capability_scenarios", "exemption_changes", "screenshots", "residual_risk",
    ]
    parts = [repr(packet)]
    if dataclasses.is_dataclass(packet) and not isinstance(packet, type):
        parts.append(json.dumps(dataclasses.asdict(packet), default=str))
    elif isinstance(packet, dict):
        parts.append(json.dumps(packet, default=str))
    else:
        try:
            parts.append(json.dumps(vars(packet), default=str))
        except TypeError:
            pass
    for name in names:
        try:
            value = field(packet, name)
        except (KeyError, AttributeError):
            continue
        parts.append(repr(value))
        parts.append(json.dumps(value, default=str))
    return "\n".join(parts)


def _assert_no_generated_diff(text):
    for marker in ALL_MARKERS:
        assert marker not in text, "generated-code content " + repr(marker) + " found in packet"
        assert marker.lower() not in text, "generated-code content " + repr(marker.lower()) + " found in packet"
    for header in ("a/gen/foo/", "b/gen/foo/"):
        assert header not in text, "generated-code diff header " + repr(header) + " found in packet"


def test_ac_packet_010_library_packet_has_no_generated_code_diff(tmp_path):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)

    packet = review_packet_builder.build_review_packet(["comp-foo", "R-FOO-001"], repo_root)

    # The packet was built and carries its spec diff section.
    spec_diff = field(packet, "spec_diff")
    assert isinstance(spec_diff, str)

    _assert_no_generated_diff(_packet_text(packet))


def test_ac_packet_010_cli_json_packet_has_no_generated_code_diff(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    _build_repo(repo_root)

    code = review_packet_builder.main([
        "review-packet", "build",
        "--changed=comp-foo", "--changed", "R-FOO-001",
        "--repo-root", str(repo_root),
        "--format=json",
    ])
    captured = capsys.readouterr()
    assert code == 0, captured.err

    document = json.loads(captured.out)
    assert "spec_diff" in document

    _assert_no_generated_diff(captured.out)
    _assert_no_generated_diff(json.dumps(document))