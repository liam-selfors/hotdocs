# hotdocs-criterion: sha256:d5fc73b84e87276180c8cb4741979f33e30cad2da9f739cc75a7f43e1fb1f215
"""AC-PACKET-014: the markdown rendering carries every section's real content.

Covers: R-PACKET-012
"""

import os
import re
import subprocess

import review_packet_builder


SPEC_MARKER = "SPECDIFFMARKER the foo MUST also frobnicate quietly"
LICENSE_PACKAGE = "gplthing-zz"
LICENSE_FILE = "gen/foo/vendor_gplthing_zz.py"
SECRET_FILE = "a/b.py"
CAPABILITY_ID = "P-FOO-CAP"
SEALED_COMPONENT = "comp-bar"
PINNED_COMPONENT = "comp-baz"
REGEN_COMPONENT = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------- git helpers

def _git_env():
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "author@example.invalid"
    env["GIT_COMMITTER_NAME"] = "Test Author"
    env["GIT_COMMITTER_EMAIL"] = "author@example.invalid"
    return env


def _git(repo, *args):
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"] + list(args),
        cwd=str(repo),
        env=_git_env(),
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, "git " + " ".join(args) + " failed: " + result.stderr
    return result.stdout


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ------------------------------------------------------------ report pieces

def _verification_report(mutation_score):
    if mutation_score is None or mutation_score >= 1.0:
        killed = 25
        survivors = []
    else:
        killed = 23
        survivors = ["foo.py:12: a < b -> a >= b", "foo.py:30: x + 1 -> x - 1"]
    return {
        "component_id": REGEN_COMPONENT,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": mutation_score,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": killed,
        "mutation_survivors": survivors,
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


def _license_scan(flagged):
    if flagged:
        return {
            "gate_version": "license_scanner@1.0.0",
            "blocked": True,
            "findings": [
                {
                    "package": LICENSE_PACKAGE,
                    "license": "GPL-3.0-only",
                    "file": LICENSE_FILE,
                }
            ],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        }
    return {
        "gate_version": "license_scanner@1.0.0",
        "blocked": False,
        "findings": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _secret_scan(flagged):
    matches = []
    if flagged:
        matches = [
            {"rule_id": "AWS Access Key", "risk_tier": "high", "file": SECRET_FILE, "line": 3}
        ]
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": bool(matches),
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _verify_report(flagged):
    components = {
        REGEN_COMPONENT: {
            "hit": True,
            "reason": None,
            "verification_report": _verification_report(0.92 if flagged else 1.0),
            "license_scan": _license_scan(flagged),
            "secret_scan": _secret_scan(False),
            "environment_changes": [],
        }
    }
    capabilities = {}
    if flagged:
        capabilities[CAPABILITY_ID] = {
            "hit": True,
            "reason": None,
            "capability_scenario_report": {
                CAPABILITY_ID: {"overall": "pass", "scenarios": []}
            },
            "environment_changes": [],
        }
    return {
        "scope": "blast-radius",
        "ready": not flagged,
        "components": components,
        "capabilities": capabilities,
        "secret_scan": _secret_scan(flagged),
        "not_ready_reasons": (
            ["secret scan flagged: " + SECRET_FILE + ":3"] if flagged else []
        ),
    }


def _fake_tracker_source(report, log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "_LOG_PATH = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness ' + repr(changed_ids))\n"
        "    import copy\n"
        "    return copy.deepcopy(_REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures ' + repr(component_id))\n"
        "    return []\n"
    )


# ---------------------------------------------------------------- fixture

def _component_md(cid, slug, extra_lines):
    return (
        "---\n"
        "id: " + cid + "\n"
        "title: " + slug.capitalize() + " component\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        + "".join(line + "\n" for line in extra_lines)
        + "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )


def _add_component_units(repo, slug, upper):
    rid = "R-" + upper + "-001"
    acid = "AC-" + upper + "-001"
    _write(
        repo / "specs" / "components" / slug / "requirements" / (rid + ".md"),
        "# " + rid + "\n\n**" + rid + "** — The " + slug + " MUST frob.\n",
    )
    _write(
        repo / "specs" / "components" / slug / "acceptance" / (acid + ".md"),
        "# " + acid + "\n\nCovers: " + rid + "\nKind: compiled\n\n"
        "```gherkin\nGiven a " + slug + "\nWhen it frobs\nThen it frobbed\n```\n",
    )


def _build_repo(tmp_path, flagged):
    repo = tmp_path / "repo"
    repo.mkdir()
    log_path = tmp_path / "tracker-calls.log"

    _git(repo, "init")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")

    # --- base state ---
    _write(
        repo / "specs" / "components" / "foo" / "component.md",
        _component_md(REGEN_COMPONENT, "foo", ["realizes: [" + CAPABILITY_ID + "]"]),
    )
    _add_component_units(repo, "foo", "FOO")
    _write(
        repo / "specs" / "components" / "bar" / "component.md",
        _component_md(SEALED_COMPONENT, "bar", []),
    )
    _add_component_units(repo, "bar", "BAR")
    _write(
        repo / "specs" / "components" / "baz" / "component.md",
        _component_md(PINNED_COMPONENT, "baz", []),
    )
    _add_component_units(repo, "baz", "BAZ")
    _write(
        repo / "specs" / "capabilities" / (CAPABILITY_ID + ".md"),
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "realizes: [" + REGEN_COMPONENT + "]\n"
        "---\n"
        "\n"
        "# " + CAPABILITY_ID + "\n"
        "\n"
        "A fixture capability.\n",
    )
    _write(repo / "gen" / "foo" / "foo.py", "def frob():\n    return 1\n")
    _write(repo / "gen" / "baz" / "baz.py", "def frob():\n    return 2\n")
    _write(
        repo / "gen" / "provenance-tracker" / "provenance_tracker.py",
        _fake_tracker_source(_verify_report(flagged), log_path),
    )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "base")
    base_sha = _git(repo, "rev-parse", "HEAD").strip()
    _git(repo, "update-ref", "refs/remotes/origin/main", base_sha)

    # --- this PR ---
    _git(repo, "checkout", "-b", "pr-branch")
    req = repo / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md"
    _write(req, req.read_text(encoding="utf-8") + "\n" + SPEC_MARKER + "\n")
    if flagged:
        _write(
            repo / "specs" / "components" / "bar" / "component.md",
            _component_md(
                SEALED_COMPONENT, "bar", ["sealed: true", "source_path: legacy/bar/"]
            ),
        )
        _write(
            repo / "gen" / "baz" / ".overrides.json",
            '{\n  "files": ["baz.py"]\n}\n',
        )
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "this PR")
    return repo, log_path


# ------------------------------------------------------------ markdown parsing

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def _find_section(markdown, predicate, level=None):
    lines = markdown.splitlines()
    headings = []
    for index, line in enumerate(lines):
        match = _HEADING.match(line)
        if match:
            headings.append((index, len(match.group(1)), match.group(2).strip()))
    for position, (index, lvl, text) in enumerate(headings):
        if level is not None and lvl != level:
            continue
        if not predicate(text.lower()):
            continue
        end = len(lines)
        for later_index, later_lvl, _ in headings[position + 1:]:
            if later_lvl <= lvl:
                end = later_index
                break
        return "\n".join(lines[index + 1:end])
    return None


def _labeled_segment(body, label, all_labels):
    start = body.find(label)
    assert start != -1, "label " + repr(label) + " missing from:\n" + body
    end = len(body)
    for other in all_labels:
        if other == label:
            continue
        pos = body.find(other)
        if pos > start and pos < end:
            end = pos
    return body[start + len(label):end]


def _run(repo, capsys):
    capsys.readouterr()
    code = review_packet_builder.main(
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo)]
    )
    out = capsys.readouterr().out
    return code, out


# ------------------------------------------------------------------- tests

def test_ac_packet_014_markdown_renders_real_detail_in_each_section(tmp_path, capsys):
    repo, log_path = _build_repo(tmp_path, flagged=True)

    code, md = _run(repo, capsys)
    assert code == 0, md
    assert log_path.is_file() and "check_readiness" in log_path.read_text(encoding="utf-8")

    license_body = _find_section(md, lambda t: "license" in t, level=3)
    assert license_body is not None, "no ### License Scan section:\n" + md
    assert LICENSE_PACKAGE in license_body or LICENSE_FILE in license_body, license_body

    secret_body = _find_section(md, lambda t: "secret" in t, level=3)
    assert secret_body is not None, "no ### Secret Scan section:\n" + md
    assert SECRET_FILE in secret_body, secret_body

    residual_body = _find_section(md, lambda t: "residual" in t)
    assert residual_body is not None, "no residual-risk section:\n" + md
    assert REGEN_COMPONENT in residual_body, residual_body
    assert "0.92" in residual_body, residual_body

    capability_body = _find_section(md, lambda t: "capabilit" in t)
    assert capability_body is not None, "no Capability Scenarios section:\n" + md
    assert CAPABILITY_ID in capability_body, capability_body

    exemption_body = _find_section(md, lambda t: "exemption" in t)
    assert exemption_body is not None, "no Exemption Changes section:\n" + md
    labels = ["**Sealed:**", "**Pinned Overrides:**"]
    sealed_segment = _labeled_segment(exemption_body, "**Sealed:**", labels)
    pinned_segment = _labeled_segment(exemption_body, "**Pinned Overrides:**", labels)
    assert SEALED_COMPONENT in sealed_segment, exemption_body
    assert PINNED_COMPONENT in pinned_segment, exemption_body

    diff_body = _find_section(md, lambda t: "diff" in t)
    assert diff_body is not None, "no Spec Diff section:\n" + md
    assert SPEC_MARKER in diff_body, diff_body

    req_body = _find_section(md, lambda t: "requirement" in t)
    assert req_body is not None, "no Changed Requirements section:\n" + md
    assert "R-FOO-001" in req_body, req_body

    regen_body = _find_section(md, lambda t: "regenerated" in t)
    assert regen_body is not None, "no Regenerated Components section:\n" + md
    assert REGEN_COMPONENT in regen_body, regen_body

    verification_body = _find_section(md, lambda t: "verification" in t)
    assert verification_body is not None, "no Verification Results section:\n" + md
    assert any(
        line.strip().startswith("- " + REGEN_COMPONENT) for line in verification_body.splitlines()
    ), verification_body

    hit_body = _find_section(md, lambda t: "provenance" in t and "hit" in t)
    assert hit_body is not None, "no Provenance Hit Status section:\n" + md
    assert re.search(r"-\s*" + re.escape(REGEN_COMPONENT) + r":\s*hit=true", hit_body), hit_body


def test_ac_packet_014_clean_sections_render_placeholders(tmp_path, capsys):
    repo, log_path = _build_repo(tmp_path, flagged=False)

    code, md = _run(repo, capsys)
    assert code == 0, md
    assert log_path.is_file() and "check_readiness" in log_path.read_text(encoding="utf-8")

    license_body = _find_section(md, lambda t: "license" in t, level=3)
    assert license_body is not None, "no ### License Scan section:\n" + md
    assert license_body.strip(), "License Scan section has no placeholder:\n" + md
    assert LICENSE_PACKAGE not in license_body
    assert '"blocked": true' not in license_body

    secret_body = _find_section(md, lambda t: "secret" in t, level=3)
    assert secret_body is not None, "no ### Secret Scan section:\n" + md
    assert secret_body.strip(), "Secret Scan section has no placeholder:\n" + md
    assert SECRET_FILE not in secret_body
    assert '"flagged": true' not in secret_body

    capability_body = _find_section(md, lambda t: "capabilit" in t)
    assert capability_body is not None, "no Capability Scenarios section:\n" + md
    assert capability_body.strip(), "Capability Scenarios section has no placeholder:\n" + md
    assert CAPABILITY_ID not in capability_body

    verification_body = _find_section(md, lambda t: "verification" in t)
    assert verification_body is not None, "no Verification Results section:\n" + md
    assert any(
        line.strip().startswith("- " + REGEN_COMPONENT) for line in verification_body.splitlines()
    ), verification_body