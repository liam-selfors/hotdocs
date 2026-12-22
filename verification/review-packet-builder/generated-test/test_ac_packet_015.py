# hotdocs-criterion: sha256:c116b71d4080e15fc797adc24820c0207755a80d1e259d1b146c5d029ecfdf8f
"""AC-PACKET-015 (covers R-PACKET-014): the packet's screenshots map and the
markdown rendering's "## Screenshots" section."""

import shutil
import subprocess
from pathlib import Path

import review_packet_builder


CLOSING_LINE = (
    "Screenshots are local files under .hotdocs/ (not committed); "
    "attach them to the PR to show them there."
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(component_id, title, source_path):
    return (
        "---\n"
        + "id: " + component_id + "\n"
        + "title: " + title + "\n"
        + "status: draft\n"
        + "owners: [test-team]\n"
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: " + source_path + "\n"
        + "---\n"
        + "\n"
        + "# " + title + "\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A fixture component.\n"
    )


def _write_component(repo, slug, upper):
    base = repo / "specs" / "components" / slug
    component_id = "comp-" + slug
    r_id = "R-" + upper + "-001"
    ac_id = "AC-" + upper + "-001"
    _write(base / "component.md", _component_md(component_id, slug.capitalize(), "legacy/" + slug + "/"))
    _write(
        base / "requirements" / (r_id + ".md"),
        "# " + r_id + "\n\n**" + r_id + "** — The " + slug + " component MUST do " + slug + ".\n",
    )
    _write(
        base / "acceptance" / (ac_id + ".md"),
        "# " + ac_id + "\n\nCovers: " + r_id + "\nKind: compiled\n\n"
        + "```gherkin\nGiven nothing\nWhen " + slug + " runs\nThen it does " + slug + "\n```\n",
    )
    _write(base / "constraints.md", "# Constraints\n\nNone.\n")


def _verification_report(component_id, upper):
    return {
        "component_id": component_id,
        "criteria": [
            {
                "id": "AC-" + upper + "-001",
                "covers": "R-" + upper + "-001",
                "kind": "compiled",
                "result": "pass",
            }
        ],
        "requirement_results": {"R-" + upper + "-001": "pass"},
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
        "overall": "pass",
    }


def _secret_scan_result():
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


def _license_scan_result():
    return {
        "gate_version": "license_scanner@1.0.0",
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _provenance_check_result(component_id, upper):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, upper),
        "license_scan": _license_scan_result(),
        "secret_scan": _secret_scan_result(),
        "environment_changes": [],
    }


def _verify_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": _provenance_check_result("comp-foo", "FOO"),
            "comp-bar": _provenance_check_result("comp-bar", "BAR"),
        },
        "capabilities": {},
        "secret_scan": _secret_scan_result(),
        "not_ready_reasons": [],
    }


def _stand_in_source(log_path):
    return (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        + "                    *, rerun_on_env_drift=False, rerun=None):\n"
        + "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        + "        fh.write('check_readiness\\n')\n"
        + "    return " + repr(_verify_report()) + "\n"
        + "\n"
        + "\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    return []\n"
    )


def _git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=Test",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo),
        check=True,
        capture_output=True,
    )


def _make_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    log_path = tmp_path / "stand_in_calls.log"
    _write_component(repo, "foo", "FOO")
    _write_component(repo, "bar", "BAR")
    _write(
        repo / "gen" / "provenance-tracker" / "provenance_tracker.py",
        _stand_in_source(log_path),
    )
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "fixture")
    shots = repo / ".hotdocs" / "screenshots" / "foo"
    for test_dir in ("test_ac_foo_002", "test_ac_foo_001"):
        p = shots / test_dir / "final-1.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"\x89PNG\r\n\x1a\nnot-really-a-png")
    return repo, log_path


def _render_markdown(repo, capsys):
    capsys.readouterr()
    code = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo),
            "--format=markdown",
        ]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    return out


def _screenshots_section(markdown):
    lines = markdown.splitlines()
    headings = [i for i, line in enumerate(lines) if line.startswith("## ")]
    heading_texts = [lines[i].strip() for i in headings]
    assert "## Verification Results" in heading_texts, markdown
    assert "## Screenshots" in heading_texts, markdown
    vr = heading_texts.index("## Verification Results")
    assert vr + 1 < len(heading_texts), markdown
    assert heading_texts[vr + 1] == "## Screenshots", heading_texts
    start = headings[vr + 1] + 1
    body = []
    for line in lines[start:]:
        if line.startswith("#"):
            break
        if line.strip():
            body.append(line.rstrip())
    return body


def test_ac_packet_015_screenshots(tmp_path, capsys):
    repo, log_path = _make_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["R-FOO-001"], repo)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    regenerated = list(field(packet, "regenerated_components"))
    screenshots = field(packet, "screenshots")
    expected = {
        "comp-foo": [
            ".hotdocs/screenshots/foo/test_ac_foo_001/final-1.png",
            ".hotdocs/screenshots/foo/test_ac_foo_002/final-1.png",
        ],
        "comp-bar": [],
    }
    assert {k: list(v) for k, v in dict(screenshots).items()} == expected
    assert sorted(regenerated) == sorted(expected)
    assert list(dict(screenshots).keys()) == regenerated

    markdown = _render_markdown(repo, capsys)
    assert _screenshots_section(markdown) == [
        "- comp-foo: ![test_ac_foo_001/final-1.png](.hotdocs/screenshots/foo/test_ac_foo_001/final-1.png)",
        "- comp-foo: ![test_ac_foo_002/final-1.png](.hotdocs/screenshots/foo/test_ac_foo_002/final-1.png)",
        CLOSING_LINE,
    ]


def test_ac_packet_015_no_screenshots_directory(tmp_path, capsys):
    repo, _ = _make_repo(tmp_path)
    shutil.rmtree(repo / ".hotdocs" / "screenshots")
    assert not (repo / ".hotdocs" / "screenshots").exists()

    markdown = _render_markdown(repo, capsys)
    assert _screenshots_section(markdown) == [
        "_No screenshots._",
        CLOSING_LINE,
    ]