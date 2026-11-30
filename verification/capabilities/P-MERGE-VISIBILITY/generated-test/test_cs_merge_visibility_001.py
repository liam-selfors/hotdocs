# hotdocs-criterion: sha256:71317cac25a176547eb13868fe707c1c040cc931f3ba62572b538c9f9707f3a6
import hashlib
import io
import json
import contextlib
from pathlib import Path

import llm_vision
import provenance_tracker
import provenance_tracker_ui
import ui_style


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENTS = {
    "comp-alpha": ("alpha", "R-ALPHA-001", "AC-ALPHA-001"),
    "comp-beta": ("beta", "R-BETA-001", "AC-BETA-001"),
    "comp-gamma": ("gamma", "R-GAMMA-001", "AC-GAMMA-001"),
}


FAKE_PROVENANCE_CHECKER = '''
import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LOG = REPO_ROOT / "fake-provenance-checker.log"


def _log(name, cid):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(name + " " + str(cid) + "\\n")


def _cid(args, kwargs):
    values = list(args) + list(kwargs.values())
    for v in values:
        if isinstance(v, str) and v.startswith("comp-"):
            return v
    for v in values:
        if isinstance(v, dict) and isinstance(v.get("component_id"), str):
            return v["component_id"]
        c = getattr(v, "component_id", None)
        if isinstance(c, str):
            return c
    for v in values:
        if isinstance(v, (str, Path)):
            parts = Path(str(v)).parts
            if "components" in parts:
                i = parts.index("components")
                if i + 1 < len(parts):
                    return "comp-" + parts[i + 1]
    return None


def _spec_key(cid):
    slug = cid[len("comp-"):]
    base = REPO_ROOT / "specs" / "components" / slug
    h = hashlib.sha256()
    for p in sorted(x for x in base.rglob("*") if x.is_file()):
        h.update(p.relative_to(base).as_posix().encode("utf-8"))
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
    return _spec_key(cid)


def _miss(cid, key, reason):
    return {
        "component_id": cid,
        "hit": False,
        "provenance_key": key,
        "manifest_path": None,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "reason": reason,
    }


def check_provenance(*args, **kwargs):
    cid = _cid(args, kwargs)
    _log("check_provenance", cid)
    if cid is None:
        return _miss(cid, None, "unknown component")
    key = _spec_key(cid)
    stored_path = REPO_ROOT / ".fake-provenance" / (cid + ".json")
    if not stored_path.is_file():
        return _miss(cid, key, "no provenance for current spec state")
    stored = json.loads(stored_path.read_text(encoding="utf-8"))
    if stored.get("key") != key:
        return _miss(cid, key, "no provenance for current spec state")
    return {
        "component_id": cid,
        "hit": True,
        "provenance_key": key,
        "manifest_path": str(REPO_ROOT / "gen" / cid[len("comp-"):] / ".provenance.json"),
        "verification_report": {
            "component_id": cid,
            "overall": stored.get("overall"),
            "requirement_results": stored.get("requirement_results", {}),
            "criteria": [],
        },
        "license_scan": {"blocked": False, "findings": []},
        "secret_scan": {"flagged": False, "matches": []},
        "reason": None,
    }


def check_sealed_provenance(*args, **kwargs):
    cid = _cid(args, kwargs)
    _log("check_sealed_provenance", cid)
    return _miss(cid, None, "not sealed")
'''


FAKE_SECRET_SCANNER = '''
def scan(repo_root):
    return {"flagged": False, "matches": []}
'''


def spec_key(repo_root, cid):
    slug = cid[len("comp-"):]
    base = repo_root / "specs" / "components" / slug
    h = hashlib.sha256()
    for p in sorted(x for x in base.rglob("*") if x.is_file()):
        h.update(p.relative_to(base).as_posix().encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return "sha256:" + h.hexdigest()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    graph_nodes = []
    for cid, (slug, rid, acid) in COMPONENTS.items():
        base = repo_root / "specs" / "components" / slug
        write(
            base / "component.md",
            "---\n"
            "id: " + cid + "\n"
            "title: " + slug.capitalize() + "\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "sealed: false\n"
            "---\n\n"
            "# " + slug.capitalize() + "\n\n"
            "A fixture component.\n",
        )
        write(
            base / "requirements" / (rid + ".md"),
            "# " + rid + "\n\nThe component returns a greeting.\n",
        )
        write(
            base / "acceptance" / (acid + ".md"),
            "# " + acid + "\n\nCovers: " + rid + "\n\n"
            "Given nothing\nWhen called\nThen it greets\n",
        )
        write(
            base / "interface" / "library.md",
            "# Library\n\n```\ngreet() -> str\n```\n",
        )
        write(base / "constraints.md", "# Constraints\n\nNone.\n")
        graph_nodes.append({"id": cid, "kind": "component"})
    write(
        repo_root / "verification" / "corpus-graph.json",
        json.dumps({"nodes": graph_nodes, "edges": []}),
    )
    write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        FAKE_PROVENANCE_CHECKER,
    )
    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        FAKE_SECRET_SCANNER,
    )


def generation_result(cid):
    slug = cid[len("comp-"):]
    return {
        "component_id": cid,
        "files": ["gen/" + slug + "/" + slug.replace("-", "_") + ".py"],
        "model": "anthropic:claude-opus-5-5",
        "model_call_error": None,
    }


def verification_report(cid, rid, passed):
    result = "pass" if passed else "fail"
    criterion = {"covers": rid, "result": result}
    if not passed:
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": cid,
        "overall": result,
        "requirement_results": {rid: result},
        "criteria": [criterion],
    }


def simulate_generate(repo_root, cid, passed):
    """Stand-in for one `hotdocs generate <cid>` attempt."""
    _slug, rid, _acid = COMPONENTS[cid]
    key = spec_key(repo_root, cid)
    provenance_tracker.write_attempt_record(
        cid,
        generation_result(cid),
        verification_report(cid, rid, passed),
        key,
        repo_root,
    )
    if passed:
        write(
            repo_root / ".fake-provenance" / (cid + ".json"),
            json.dumps(
                {
                    "key": key,
                    "overall": "pass",
                    "requirement_results": {rid: "pass"},
                }
            ),
        )


def attempt_count(repo_root, cid):
    d = repo_root / ".hotdocs" / "attempts" / cid
    if not d.is_dir():
        return 0
    return len([p for p in d.iterdir() if p.is_file() and p.suffix == ".json"])


def test_cs_merge_visibility_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    # Step 1: a change touching all three; two generate and verify, one fails.
    simulate_generate(repo_root, "comp-alpha", True)
    simulate_generate(repo_root, "comp-beta", True)
    simulate_generate(repo_root, "comp-gamma", False)

    report1 = provenance_tracker.check_readiness(repo_root)

    log_path = repo_root / "fake-provenance-checker.log"
    assert log_path.is_file(), "provenance-checker stand-in was never called"

    assert field(report1, "ready") is False
    comps1 = field(report1, "components")
    for cid in ("comp-alpha", "comp-beta", "comp-gamma"):
        assert cid in comps1
    assert field(comps1["comp-alpha"], "hit") is True
    assert field(comps1["comp-beta"], "hit") is True
    assert field(comps1["comp-gamma"], "hit") is False

    reasons1 = list(field(report1, "not_ready_reasons"))
    assert any("comp-gamma" in r for r in reasons1), reasons1
    assert not any("comp-alpha" in r for r in reasons1), reasons1
    assert not any("comp-beta" in r for r in reasons1), reasons1

    # The "why" is durable: recoverable without the first run's CLI output.
    assert provenance_tracker.last_requirement_failures(
        "comp-gamma", repo_root
    ) == ["R-GAMMA-001"]

    alpha_key1 = field(comps1["comp-alpha"], "provenance_key")
    beta_key1 = field(comps1["comp-beta"], "provenance_key")

    # Step 2: a spec edit to the failing component, then regenerate only it.
    req = repo_root / "specs" / "components" / "gamma" / "requirements" / "R-GAMMA-001.md"
    write(
        req,
        "# R-GAMMA-001\n\nThe component returns a greeting naming its caller.\n",
    )
    simulate_generate(repo_root, "comp-gamma", True)

    report2 = provenance_tracker.check_readiness(repo_root)

    assert field(report2, "ready") is True
    comps2 = field(report2, "components")
    for cid in ("comp-alpha", "comp-beta", "comp-gamma"):
        assert cid in comps2
        assert field(comps2[cid], "hit") is True
        vr = field(comps2[cid], "verification_report")
        assert field(vr, "overall") == "pass"
    assert list(field(report2, "not_ready_reasons")) == []

    # Unchanged components are provenance hits, not regenerated.
    assert field(comps2["comp-alpha"], "provenance_key") == alpha_key1
    assert field(comps2["comp-beta"], "provenance_key") == beta_key1
    assert attempt_count(repo_root, "comp-alpha") == 1
    assert attempt_count(repo_root, "comp-beta") == 1
    assert attempt_count(repo_root, "comp-gamma") == 2

    # The third's fresh result reflects the edited spec.
    assert field(comps2["comp-gamma"], "provenance_key") == spec_key(
        repo_root, "comp-gamma"
    )
    assert provenance_tracker.last_requirement_failures(
        "comp-gamma", repo_root
    ) == []

    # The same answer is queryable from the CLI, independent of any earlier run.
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = provenance_tracker.main(
            ["verify", "--repo-root=" + str(repo_root), "--format=json"]
        )
    assert code == 0
    printed = json.loads(out.getvalue())
    assert printed["ready"] is True
    for cid in ("comp-alpha", "comp-beta", "comp-gamma"):
        assert printed["components"][cid]["hit"] is True