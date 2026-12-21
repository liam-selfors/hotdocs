# hotdocs-criterion: sha256:c116b71d4080e15fc797adc24820c0207755a80d1e259d1b146c5d029ecfdf8f
import subprocess
from pathlib import Path

import review_packet_builder


CLOSING = "Screenshots are local files under .hotdocs/ (not committed); attach them to the PR to show them there."


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report(component_id):
    return {
        "component_id": component_id,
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


def _secret_scan():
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


def _check_result(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id),
        "license_scan": {"blocked": False, "flagged": False, "matches": []},
        "secret_scan": _secret_scan(),
        "environment_changes": [],
    }


def _verify_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": _check_result("comp-foo"),
            "comp-bar": _check_result("comp-bar"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
    }


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root), check=True, capture_output=True,
    )


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _git(repo_root, "init", "-q")
    (repo_root / "README.md").write_text("fixture\n")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "initial")

    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    source = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return " + repr(_verify_report()) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source)
    return repo_root


def _add_screenshots(repo_root):
    for name in ("test_ac_foo_002", "test_ac_foo_001"):
        d = repo_root / ".hotdocs" / "screenshots" / "foo" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "final-1.png").write_bytes(b"\x89PNG not really")


def _render_markdown(repo_root, capsys):
    capsys.readouterr()
    code = review_packet_builder.main(
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    return out


def _screenshots_section(markdown):
    lines = markdown.splitlines()
    headings = [i for i, line in enumerate(lines) if line.startswith("## ")]
    heading_texts = [lines[i].strip() for i in headings]
    assert "## Screenshots" in heading_texts, markdown
    assert "## Verification Results" in heading_texts, markdown
    pos = heading_texts.index("## Screenshots")
    assert pos > 0 and heading_texts[pos - 1] == "## Verification Results", heading_texts
    start = headings[pos] + 1
    end = headings[pos + 1] if pos + 1 < len(headings) else len(lines)
    return [line.rstrip() for line in lines[start:end] if line.strip()]


def test_ac_packet_015_screenshots(tmp_path, capsys):
    repo_root = _build_repo(tmp_path)
    _add_screenshots(repo_root)

    packet = review_packet_builder.build_review_packet(["R-FOO-001"], repo_root)
    regenerated = list(field(packet, "regenerated_components"))
    screenshots = field(packet, "screenshots")
    normalized = {k: [str(p) for p in v] for k, v in dict(screenshots).items()}

    assert normalized == {
        "comp-foo": [
            ".hotdocs/screenshots/foo/test_ac_foo_001/final-1.png",
            ".hotdocs/screenshots/foo/test_ac_foo_002/final-1.png",
        ],
        "comp-bar": [],
    }
    assert list(dict(screenshots).keys()) == regenerated

    markdown = _render_markdown(repo_root, capsys)
    assert _screenshots_section(markdown) == [
        "- comp-foo: ![test_ac_foo_001/final-1.png](.hotdocs/screenshots/foo/test_ac_foo_001/final-1.png)",
        "- comp-foo: ![test_ac_foo_002/final-1.png](.hotdocs/screenshots/foo/test_ac_foo_002/final-1.png)",
        CLOSING,
    ]


def test_ac_packet_015_no_screenshots_directory(tmp_path, capsys):
    repo_root = _build_repo(tmp_path)
    assert not (repo_root / ".hotdocs" / "screenshots").exists()

    markdown = _render_markdown(repo_root, capsys)
    assert _screenshots_section(markdown) == ["_No screenshots._", CLOSING]