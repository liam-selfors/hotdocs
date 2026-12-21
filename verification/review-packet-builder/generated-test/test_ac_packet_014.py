# hotdocs-criterion: sha256:d5fc73b84e87276180c8cb4741979f33e30cad2da9f739cc75a7f43e1fb1f215
import json
import re
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def git(repo, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(repo), check=True, capture_output=True,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ADDED_SPEC_LINE = "Added in this PR: the foo MUST also zork quietly."
OVERRIDE_MARKER = "OVERRIDE-MARKER-QQ7"
LICENSE_PACKAGE = "evilpkg-zz9"


def component_md(cid, title, extra_lines):
    return (
        "---\n"
        "id: " + cid + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        + "".join(line + "\n" for line in extra_lines)
        + "---\n\n# " + title + "\n\nA fixture component.\n"
    )


def verification_report(dirty):
    if dirty:
        score, killed, survivors = 0.92, 23, ["foo.py:12: a < b -> a >= b"]
    else:
        score, killed, survivors = 1.0, 25, []
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": score,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": killed,
        "mutation_survivors": survivors,
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "a" * 64,
                    "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
    }


def license_result(dirty):
    if dirty:
        return {
            "gate_version": "license_scanner@1.0.0",
            "blocked": True,
            "flagged": True,
            "matches": [
                {"package": LICENSE_PACKAGE, "license": "AGPL-3.0",
                 "file": "gen/foo/vendored_" + LICENSE_PACKAGE + ".py",
                 "similarity": 0.97},
            ],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        }
    return {
        "gate_version": "license_scanner@1.0.0",
        "blocked": False,
        "flagged": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_result(flagged):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": (
            [{"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}]
            if flagged else []
        ),
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def build_report(dirty):
    report = {
        "scope": "blast-radius",
        "ready": not dirty,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report(dirty),
                "license_scan": license_result(dirty),
                "secret_scan": secret_result(False),
                "environment_changes": [],
            },
        },
        "capabilities": {},
        "secret_scan": secret_result(dirty),
        "not_ready_reasons": (["repository secret scan flagged"] if dirty else []),
    }
    if dirty:
        report["capabilities"] = {
            "P-FOO-CAP": {
                "hit": True,
                "capability_scenario_report": {
                    "P-FOO-CAP": {"overall": "pass", "scenarios": []},
                },
            },
        }
    return report


def fake_tracker_source(log_path, report):
    return (
        "import copy\n\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n\n\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    with open(LOG_PATH, 'a') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return copy.deepcopy(REPORT)\n\n\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )


def build_repo(tmp_path, dirty):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "tracker.log"

    git(repo, "init")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")

    write(repo / "gen" / "provenance-tracker" / "provenance_tracker.py",
          fake_tracker_source(log, build_report(dirty)))

    foo = repo / "specs" / "components" / "foo"
    write(foo / "component.md",
          component_md("comp-foo", "Foo", ["sealed: false", "realizes: [P-FOO-CAP]"]))
    write(foo / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n**R-FOO-001** — The foo MUST frob.\n")
    write(foo / "acceptance" / "AC-FOO-001.md",
          "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\nThe foo frobs.\n")

    legacy = repo / "specs" / "components" / "legacy"
    write(legacy / "component.md",
          component_md("comp-legacy", "Legacy", ["sealed: false"]))

    pinned = repo / "specs" / "components" / "pinned"
    write(pinned / "component.md",
          component_md("comp-pinned", "Pinned", ["sealed: false"]))
    write(repo / "gen" / "pinned" / "pinned.py", "VALUE = 1\n")

    git(repo, "add", "-A")
    git(repo, "commit", "-m", "base")
    git(repo, "checkout", "-b", "feature")

    # This PR's changes.
    write(foo / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n**R-FOO-001** — The foo MUST frob.\n" + ADDED_SPEC_LINE + "\n")
    if dirty:
        write(legacy / "component.md",
              component_md("comp-legacy", "Legacy",
                            ["sealed: true", "source_path: legacy/legacy/"]))
        write(repo / "gen" / "pinned" / ".overrides.json",
              json.dumps({"files": ["pinned.py"], "reason": OVERRIDE_MARKER},
                         indent=2, sort_keys=True) + "\n")

    git(repo, "add", "-A")
    git(repo, "commit", "-m", "pr change")
    return repo, log


def headings(lines):
    out = []
    in_fence = False
    for i, line in enumerate(lines):
        if line.lstrip().startswith("```") or line.lstrip().startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def section(md, pattern):
    lines = md.splitlines()
    heads = headings(lines)
    for idx, (i, level, title) in enumerate(heads):
        if re.search(pattern, title, re.IGNORECASE):
            end = len(lines)
            for (j, level2, _) in heads[idx + 1:]:
                if level2 <= level:
                    end = j
                    break
            return "\n".join(lines[i + 1:end])
    raise AssertionError(
        "no section heading matching " + repr(pattern) + " in markdown:\n" + md
    )


def run(capsys, argv):
    capsys.readouterr()
    rc = review_packet_builder.main(argv)
    out = capsys.readouterr().out
    return rc, out


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

def test_markdown_renders_real_detail_for_every_section(tmp_path, capsys):
    repo, log = build_repo(tmp_path, dirty=True)

    rc, md = run(capsys, ["review-packet", "build", "--changed=R-FOO-001",
                          "--repo-root=" + str(repo)])
    assert rc == 0, md
    assert log.is_file() and log.read_text().strip(), "fake provenance-tracker never ran"

    # License flag: its own detail, not just "blocked".
    lic = section(md, r"license")
    assert LICENSE_PACKAGE in lic, lic

    # Secret flag: its own detail, not just "flagged".
    sec = section(md, r"secret")
    assert "a/b.py" in sec, sec

    # Residual risk: the packet's own message, rendered.
    rc_json, js = run(capsys, ["review-packet", "build", "--changed=R-FOO-001",
                               "--repo-root=" + str(repo), "--format=json"])
    assert rc_json == 0, js
    packet = json.loads(js)
    risks = field(packet, "residual_risk")
    assert len(risks) >= 1, risks
    risk_sec = section(md, r"residual")
    for risk in risks:
        msg = field(risk, "message")
        assert isinstance(msg, str) and msg.strip()
        assert msg in risk_sec or json.dumps(msg) in risk_sec, (msg, risk_sec)

    # Capability scenario id.
    cap = section(md, r"capabilit")
    assert "P-FOO-CAP" in cap, cap

    # Exemption changes: sealed and pinned-override component ids under their labels.
    ex = section(md, r"exemption")
    si = ex.find("**Sealed:**")
    pi = ex.find("**Pinned Overrides:**")
    assert si >= 0 and pi >= 0, ex
    if si < pi:
        sealed_seg, pinned_seg = ex[si:pi], ex[pi:]
    else:
        pinned_seg, sealed_seg = ex[pi:si], ex[si:]
    assert "comp-legacy" in sealed_seg, ex
    assert "comp-pinned" in pinned_seg, ex

    # Spec diff: the line this PR added under specs/, and nothing outside specs/.
    diff = section(md, r"spec\s+diff")
    assert ADDED_SPEC_LINE in diff, diff
    assert OVERRIDE_MARKER not in diff, diff
    assert ".overrides.json" not in diff, diff
    assert "provenance_tracker.py" not in diff, diff

    # Changed requirements.
    changed = section(md, r"\bchanged\b")
    assert "R-FOO-001" in changed, changed

    # Regenerated component id.
    regen = section(md, r"regenerat")
    assert "comp-foo" in regen, regen

    # Verification results for it.
    ver = section(md, r"verification\s+result")
    assert "comp-foo" in ver, ver

    # Provenance hit status.
    hit = section(md, r"provenance\s+hit")
    assert re.search(r"-\s*comp-foo:\s*hit=true", hit), hit


def test_markdown_renders_clean_placeholders_when_nothing_flagged(tmp_path, capsys):
    repo, log = build_repo(tmp_path, dirty=False)

    rc, md = run(capsys, ["review-packet", "build", "--changed=R-FOO-001",
                          "--repo-root=" + str(repo)])
    assert rc == 0, md
    assert log.is_file() and log.read_text().strip(), "fake provenance-tracker never ran"

    lic = section(md, r"license")
    assert lic.strip(), "License Scan section has no placeholder:\n" + md
    assert "comp-foo" not in lic, lic

    sec = section(md, r"secret")
    assert sec.strip(), "Secret Scan section has no placeholder:\n" + md
    assert "comp-foo" not in sec, sec
    assert "a/b.py" not in sec, sec

    cap = section(md, r"capabilit")
    assert cap.strip(), "Capability Scenarios section has no placeholder:\n" + md
    assert "P-" not in cap, cap

    ver = section(md, r"verification\s+result")
    assert "comp-foo" in ver, ver