# hotdocs-criterion: sha256:ddd2d41ff4e16cd516b9791378987c2b2a5403d188d2e4fccbe44db6ab4a1370
import hashlib
import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENTS = ["comp-alpha", "comp-beta", "comp-gamma"]
REQ_IDS = {"comp-alpha": "R-ALPHA-001", "comp-beta": "R-BETA-001", "comp-gamma": "R-GAMMA-001"}
AC_IDS = {"comp-alpha": "AC-ALPHA-001", "comp-beta": "AC-BETA-001", "comp-gamma": "AC-GAMMA-001"}


def slug_of(cid):
    return cid[len("comp-"):]


def spec_hash(repo_root, cid):
    base = Path(repo_root) / "specs" / "components" / slug_of(cid)
    h = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(base)).encode("utf-8"))
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return "sha256:" + h.hexdigest()


def write_component(repo_root, cid, requirement_text):
    slug = slug_of(cid)
    base = repo_root / "specs" / "components" / slug
    (base / "requirements").mkdir(parents=True, exist_ok=True)
    (base / "acceptance").mkdir(parents=True, exist_ok=True)
    (base / "interface").mkdir(parents=True, exist_ok=True)
    (base / "component.md").write_text(
        "---\n"
        + "id: " + cid + "\n"
        + "title: " + slug.capitalize() + "\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "sealed: false\n"
        + "depends_on: []\n"
        + "---\n\n"
        + "# " + slug.capitalize() + "\n\n"
        + "A fixture component.\n"
    )
    rid = REQ_IDS[cid]
    acid = AC_IDS[cid]
    (base / "requirements" / (rid + ".md")).write_text(
        "# " + rid + "\n\n" + requirement_text + "\n"
    )
    (base / "acceptance" / (acid + ".md")).write_text(
        "# " + acid + "\n\nCovers: " + rid + "\n\nGiven x When y Then z.\n"
    )
    (base / "interface" / "library.md").write_text(
        "# Library\n\n```\nrun() -> str\n```\n"
    )
    (base / "constraints.md").write_text("# Constraints\n\nNone.\n")


def verification_report(cid, overall):
    rid = REQ_IDS[cid]
    acid = AC_IDS[cid]
    crit = {"criterion_id": acid, "covers": rid, "result": overall}
    if overall == "fail":
        crit["failure_origin"] = "implementation"
    return {
        "component_id": cid,
        "overall": overall,
        "requirement_results": {rid: overall},
        "criteria": [crit],
    }


def generation_result(cid):
    return {
        "component_id": cid,
        "files": ["gen/" + slug_of(cid) + "/" + slug_of(cid).replace("-", "_") + ".py"],
        "model": "anthropic:claude-opus-5-5",
        "model_call_error": None,
    }


def simulate_generate(repo_root, cid, overall):
    """Stand-in for one `hotdocs generate <cid>`: writes the component's
    provenance manifest and records the attempt through provenance-tracker."""
    key = spec_hash(repo_root, cid)
    gen_dir = repo_root / "gen" / slug_of(cid)
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / (slug_of(cid).replace("-", "_") + ".py")).write_text("def run():\n    return 'ok'\n")
    report = verification_report(cid, overall)
    (gen_dir / ".provenance.json").write_text(
        json.dumps({"component_id": cid, "spec_bundle_hash": key, "verification_report": report})
    )
    provenance_tracker.write_attempt_record(
        cid, generation_result(cid), report, key, repo_root
    )


FAKE_CHECKER_BODY = '''
import hashlib
import json
from pathlib import Path


def _log(name, cid):
    with open(LOG_PATH, "a") as f:
        f.write(name + " " + str(cid) + "\\n")


def _cid(args, kwargs):
    for v in list(args) + list(kwargs.values()):
        if isinstance(v, str) and v.startswith("comp-"):
            return v
        if isinstance(v, dict) and isinstance(v.get("component_id"), str):
            return v["component_id"]
        c = getattr(v, "component_id", None)
        if isinstance(c, str):
            return c
    return None


def _spec_hash(cid):
    base = REPO_ROOT / "specs" / "components" / cid[len("comp-"):]
    h = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(base)).encode("utf-8"))
            h.update(b"\\0")
            h.update(p.read_bytes())
            h.update(b"\\0")
    return "sha256:" + h.hexdigest()


def current_sealed_key(*args, **kwargs):
    _log("current_sealed_key", _cid(args, kwargs))
    return None


def current_provenance_key(*args, **kwargs):
    cid = _cid(args, kwargs)
    _log("current_provenance_key", cid)
    if cid is None:
        return None
    return _spec_hash(cid)


def _result(cid, hit, reason, current_key, manifest_key, report):
    return {
        "component_id": cid,
        "hit": hit,
        "reason": reason,
        "current_key": current_key,
        "manifest_key": manifest_key,
        "verification_report": report,
        "license_scan": {"blocked": False, "findings": []} if hit else None,
        "secret_scan": {"flagged": False, "matches": []} if hit else None,
    }


def check_provenance(*args, **kwargs):
    cid = _cid(args, kwargs)
    _log("check_provenance", cid)
    current = _spec_hash(cid)
    manifest_path = REPO_ROOT / "gen" / cid[len("comp-"):] / ".provenance.json"
    if not manifest_path.is_file():
        return _result(cid, False, "no manifest", current, None, None)
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("spec_bundle_hash") != current:
        return _result(cid, False, "spec changed since manifest", current,
                       manifest.get("spec_bundle_hash"), None)
    return _result(cid, True, None, current, manifest["spec_bundle_hash"],
                   manifest["verification_report"])


def check_sealed_provenance(*args, **kwargs):
    cid = _cid(args, kwargs)
    _log("check_sealed_provenance", cid)
    return _result(cid, False, "not sealed", None, None, None)
'''


def write_fakes(repo_root, log_path):
    checker_dir = repo_root / "gen" / "provenance-checker"
    checker_dir.mkdir(parents=True, exist_ok=True)
    (checker_dir / "provenance_checker.py").write_text(
        "from pathlib import Path\n"
        + "REPO_ROOT = Path(" + repr(str(repo_root)) + ")\n"
        + "LOG_PATH = " + repr(str(log_path)) + "\n"
        + FAKE_CHECKER_BODY
    )
    scanner_dir = repo_root / "gen" / "secret-scanner"
    scanner_dir.mkdir(parents=True, exist_ok=True)
    (scanner_dir / "secret_scanner.py").write_text(
        "def scan(repo_root):\n"
        + "    return {'flagged': False, 'matches': []}\n"
    )


def write_corpus_graph(repo_root):
    vdir = repo_root / "verification"
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / "corpus-graph.json").write_text(json.dumps({
        "nodes": [{"id": c, "kind": "component"} for c in COMPONENTS],
        "edges": [],
    }))


def attempt_files(repo_root, cid):
    d = repo_root / ".hotdocs" / "attempts" / cid
    return sorted(d.glob("*.json")) if d.is_dir() else []


def is_ready_entry(entry):
    if not field(entry, "hit"):
        return False
    report = field(entry, "verification_report")
    return field(report, "overall") == "pass"


def test_cs_merge_visibility_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "checker-calls.log"
    write_fakes(repo_root, log_path)
    write_corpus_graph(repo_root)
    for cid in COMPONENTS:
        write_component(repo_root, cid, "The component MUST do its job.")

    # One change touching all three: two generate and verify, one fails.
    simulate_generate(repo_root, "comp-alpha", "pass")
    simulate_generate(repo_root, "comp-beta", "pass")
    simulate_generate(repo_root, "comp-gamma", "fail")

    manifests_before = {
        cid: (repo_root / "gen" / slug_of(cid) / ".provenance.json").read_text()
        for cid in ("comp-alpha", "comp-beta")
    }

    # First query, straight from provenance, no CLI output involved.
    report1 = provenance_tracker.check_readiness(repo_root)
    assert log_path.is_file() and log_path.read_text().strip(), "fake provenance-checker never ran"

    assert field(report1, "ready") is False
    comps1 = field(report1, "components")
    for cid in COMPONENTS:
        assert cid in comps1
    assert is_ready_entry(comps1["comp-alpha"])
    assert is_ready_entry(comps1["comp-beta"])
    assert not is_ready_entry(comps1["comp-gamma"])

    reasons1 = list(field(report1, "not_ready_reasons"))
    assert any("comp-gamma" in r for r in reasons1), reasons1
    assert not any("comp-alpha" in r for r in reasons1), reasons1
    assert not any("comp-beta" in r for r in reasons1), reasons1

    # The failing requirement is recoverable from stored attempts alone.
    assert provenance_tracker.last_requirement_failures("comp-gamma", repo_root) == ["R-GAMMA-001"]

    # Spec edit to the failing component, then a second generate of it only.
    write_component(repo_root, "comp-gamma", "The component MUST do its job, clarified.")
    simulate_generate(repo_root, "comp-gamma", "pass")

    report2 = provenance_tracker.check_readiness(repo_root)
    comps2 = field(report2, "components")

    # Unchanged components: still ready, provenance hits, not regenerated.
    for cid in ("comp-alpha", "comp-beta"):
        assert is_ready_entry(comps2[cid])
        assert comps2[cid] == comps1[cid]
        assert len(attempt_files(repo_root, cid)) == 1
        assert (repo_root / "gen" / slug_of(cid) / ".provenance.json").read_text() == manifests_before[cid]

    # Third component: its fresh result.
    gamma2 = comps2["comp-gamma"]
    assert is_ready_entry(gamma2)
    assert field(gamma2, "current_key") == spec_hash(repo_root, "comp-gamma")
    assert field(gamma2, "current_key") != field(comps1["comp-gamma"], "current_key")
    assert len(attempt_files(repo_root, "comp-gamma")) == 2

    reasons2 = list(field(report2, "not_ready_reasons"))
    assert not any(cid in r for r in reasons2 for cid in COMPONENTS), reasons2
    assert field(report2, "ready") is True
    assert provenance_tracker.last_requirement_failures("comp-gamma", repo_root) == []