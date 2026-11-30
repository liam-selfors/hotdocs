# hotdocs-criterion: sha256:85d7ff2286b536ac1646b48d76920036e390f60cdb67c294580083c35d5c705e
import hashlib
import json
from pathlib import Path

import llm_vision
import provenance_tracker
import provenance_tracker_ui
import ui_style


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def maybe_field(value, name, default=None):
    if value is None:
        return default
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


COMPONENTS = {
    "comp-alpha": ["R-ALPHA-001"],
    "comp-beta": ["R-BETA-001"],
    "comp-gamma": ["R-GAMMA-001", "R-GAMMA-002"],
}


FAKE_CHECKER_BODY = '''
import hashlib
import json
from pathlib import Path


def _log(line):
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\\n")


def _component_id(args, kwargs):
    if "component_id" in kwargs and isinstance(kwargs["component_id"], str):
        cid = kwargs["component_id"]
        return cid if cid.startswith("comp-") else "comp-" + cid
    for a in args:
        if isinstance(a, str) and a.startswith("comp-"):
            return a
        if isinstance(a, dict) and isinstance(a.get("component_id"), str):
            return a["component_id"]
        cid = getattr(a, "component_id", None)
        if isinstance(cid, str):
            return cid
    for a in args:
        if isinstance(a, str) and "/" not in a and a:
            return "comp-" + a
    return None


def _repo_root(args, kwargs):
    rr = kwargs.get("repo_root")
    if rr is not None:
        return Path(rr)
    for a in args:
        if isinstance(a, Path) and a.is_dir():
            return a
    return Path(REPO_ROOT)


def _slug(cid):
    return cid[len("comp-"):] if cid.startswith("comp-") else cid


def _key(repo_root, cid):
    base = Path(repo_root) / "specs" / "components" / _slug(cid)
    h = hashlib.sha256()
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            if p.is_file():
                h.update(str(p.relative_to(base)).encode("utf-8"))
                h.update(b"\\0")
                h.update(p.read_bytes())
                h.update(b"\\0")
    return "sha256:" + h.hexdigest()


def current_sealed_key(*args, **kwargs):
    _log("current_sealed_key " + str(_component_id(args, kwargs)))
    return None


def current_provenance_key(*args, **kwargs):
    cid = _component_id(args, kwargs)
    _log("current_provenance_key " + str(cid))
    return _key(_repo_root(args, kwargs), cid)


def check_provenance(*args, **kwargs):
    cid = _component_id(args, kwargs)
    rr = _repo_root(args, kwargs)
    _log("check_provenance " + str(cid))
    key = _key(rr, cid)
    stored_path = Path(rr) / ".fake-provenance" / (_slug(cid) + ".json")
    stored = None
    if stored_path.is_file():
        stored = json.loads(stored_path.read_text(encoding="utf-8"))
    if stored is not None and stored.get("key") == key:
        return {
            "component_id": cid,
            "hit": True,
            "current_key": key,
            "stored_key": stored["key"],
            "verification_report": stored["verification_report"],
            "license_scan": {"blocked": False, "findings": []},
            "secret_scan": {"flagged": False, "matches": []},
            "reason": None,
        }
    return {
        "component_id": cid,
        "hit": False,
        "current_key": key,
        "stored_key": stored.get("key") if stored else None,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "reason": "no provenance for current spec state",
    }


def check_sealed_provenance(*args, **kwargs):
    cid = _component_id(args, kwargs)
    _log("check_sealed_provenance " + str(cid))
    return {
        "component_id": cid,
        "hit": False,
        "current_key": None,
        "stored_key": None,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "reason": "not sealed",
    }
'''


FAKE_SCANNER_BODY = '''
def scan(repo_root):
    return {"flagged": False, "matches": []}
'''


def write_component(repo_root, cid, req_ids, extra_text=""):
    slug = cid[len("comp-"):]
    base = repo_root / "specs" / "components" / slug
    (base / "requirements").mkdir(parents=True, exist_ok=True)
    (base / "acceptance").mkdir(parents=True, exist_ok=True)
    (base / "interface").mkdir(parents=True, exist_ok=True)
    (base / "component.md").write_text(
        "---\n"
        "id: " + cid + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n"
        "# " + slug.capitalize() + "\n\nA fixture component.\n",
        encoding="utf-8",
    )
    (base / "constraints.md").write_text("# Constraints\n\nNone.\n", encoding="utf-8")
    (base / "interface" / "library.md").write_text(
        "# Library\n\n```\nrun() -> int\n```\n", encoding="utf-8"
    )
    for rid in req_ids:
        (base / "requirements" / (rid + ".md")).write_text(
            "# " + rid + "\n\nThe component behaves as stated." + extra_text + "\n",
            encoding="utf-8",
        )
        ac = rid.replace("R-", "AC-", 1)
        (base / "acceptance" / (ac + ".md")).write_text(
            "# " + ac + "\n\nCovers: " + rid + "\n\nGiven x When y Then z\n",
            encoding="utf-8",
        )


def spec_key(repo_root, cid):
    base = repo_root / "specs" / "components" / cid[len("comp-"):]
    h = hashlib.sha256()
    for p in sorted(base.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(base)).encode("utf-8"))
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return "sha256:" + h.hexdigest()


def simulate_generate(repo_root, cid, failing_ids):
    """One `hotdocs generate` attempt: record it, and on a pass, record provenance."""
    req_ids = COMPONENTS[cid]
    slug = cid[len("comp-"):]
    module = slug.replace("-", "_")
    gen_dir = repo_root / "gen" / slug
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / (module + ".py")).write_text("def run():\n    return 1\n", encoding="utf-8")
    key = spec_key(repo_root, cid)
    generation = {
        "component_id": cid,
        "files": ["gen/" + slug + "/" + module + ".py"],
        "model": "anthropic:claude-opus-5-5",
        "model_call_error": None,
        "spec_bundle_hash": key,
    }
    requirement_results = {}
    criteria = []
    for rid in req_ids:
        res = "fail" if rid in failing_ids else "pass"
        requirement_results[rid] = res
        crit = {"criterion_id": rid.replace("R-", "AC-", 1), "covers": rid, "result": res}
        if res == "fail":
            crit["failure_origin"] = "implementation"
        criteria.append(crit)
    overall = "fail" if failing_ids else "pass"
    verification = {
        "component_id": cid,
        "overall": overall,
        "requirement_results": requirement_results,
        "criteria": criteria,
    }
    provenance_tracker.write_attempt_record(cid, generation, verification, key, repo_root)
    if overall == "pass":
        prov_dir = repo_root / ".fake-provenance"
        prov_dir.mkdir(parents=True, exist_ok=True)
        (prov_dir / (slug + ".json")).write_text(
            json.dumps({"key": key, "verification_report": verification}), encoding="utf-8"
        )


def attempt_count(repo_root, cid):
    d = repo_root / ".hotdocs" / "attempts" / cid
    if not d.is_dir():
        return 0
    return len(list(d.glob("*.json")))


def assert_ready_component(report, cid):
    comps = field(report, "components")
    assert cid in comps, cid
    entry = comps[cid]
    assert field(entry, "hit") is True, (cid, entry)
    assert field(field(entry, "verification_report"), "overall") == "pass", (cid, entry)


def test_cs_merge_visibility_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "checker_calls.log"

    for cid, req_ids in COMPONENTS.items():
        write_component(repo_root, cid, req_ids)

    checker_dir = repo_root / "gen" / "provenance-checker"
    checker_dir.mkdir(parents=True)
    (checker_dir / "provenance_checker.py").write_text(
        "REPO_ROOT = " + repr(str(repo_root)) + "\n"
        + "LOG_PATH = " + repr(str(log_path)) + "\n"
        + FAKE_CHECKER_BODY,
        encoding="utf-8",
    )
    scanner_dir = repo_root / "gen" / "secret-scanner"
    scanner_dir.mkdir(parents=True)
    (scanner_dir / "secret_scanner.py").write_text(FAKE_SCANNER_BODY, encoding="utf-8")

    # A change touching all three: two generate and verify, one fails verification.
    simulate_generate(repo_root, "comp-alpha", [])
    simulate_generate(repo_root, "comp-beta", [])
    simulate_generate(repo_root, "comp-gamma", ["R-GAMMA-002"])

    # First query, from durable state only.
    first = provenance_tracker.check_readiness(repo_root)

    assert log_path.is_file() and "check_provenance" in log_path.read_text(encoding="utf-8")
    assert field(first, "ready") is False
    comps1 = field(first, "components")
    assert set(["comp-alpha", "comp-beta", "comp-gamma"]) <= set(comps1.keys())
    assert_ready_component(first, "comp-alpha")
    assert_ready_component(first, "comp-beta")

    gamma1 = comps1["comp-gamma"]
    gamma1_ready = (
        field(gamma1, "hit") is True
        and maybe_field(maybe_field(gamma1, "verification_report"), "overall") == "pass"
    )
    assert not gamma1_ready, gamma1

    reasons1 = list(field(first, "not_ready_reasons"))
    assert any("comp-gamma" in r for r in reasons1), reasons1
    assert not any("comp-alpha" in r for r in reasons1), reasons1
    assert not any("comp-beta" in r for r in reasons1), reasons1

    # Why not: recoverable from durable state, not CLI output.
    assert list(provenance_tracker.last_requirement_failures("comp-gamma", repo_root)) == ["R-GAMMA-002"]

    # Spec edit to the failing component, then a second generate of it alone.
    write_component(repo_root, "comp-gamma", COMPONENTS["comp-gamma"], extra_text=" Clarified.")
    simulate_generate(repo_root, "comp-gamma", [])

    second = provenance_tracker.check_readiness(repo_root)

    comps2 = field(second, "components")
    assert set(["comp-alpha", "comp-beta", "comp-gamma"]) <= set(comps2.keys())
    # Unchanged components still ready, as provenance hits ...
    assert_ready_component(second, "comp-alpha")
    assert_ready_component(second, "comp-beta")
    # ... and not regenerated.
    assert attempt_count(repo_root, "comp-alpha") == 1
    assert attempt_count(repo_root, "comp-beta") == 1
    assert attempt_count(repo_root, "comp-gamma") == 2
    # The third's fresh result.
    assert_ready_component(second, "comp-gamma")

    reasons2 = list(field(second, "not_ready_reasons"))
    assert not any("comp-gamma" in r for r in reasons2), reasons2
    assert not any("comp-alpha" in r for r in reasons2), reasons2
    assert not any("comp-beta" in r for r in reasons2), reasons2
    assert field(second, "ready") is True, reasons2
    assert list(provenance_tracker.last_requirement_failures("comp-gamma", repo_root)) == []