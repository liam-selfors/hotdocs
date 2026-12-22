# hotdocs-criterion: sha256:d1ddc65ca5e0f85ed8e2ca4046347d4ff486a97bde3af426dd0a6a6514182169
"""CS-MERGE-VISIBILITY-001: merge status is visible and recoverable.

Three unsealed components share one change. Two generate and verify; one
fails verification. A developer queries provenance-tracker, edits the failing
component's spec, regenerates only that component, and queries again. Both
queries are answered live from provenance, with no CLI output kept from the
first run.
"""

import hashlib
import json
from pathlib import Path

import llm_vision  # noqa: F401  (bundle-mandated import)
import provenance_tracker
import provenance_tracker_ui  # noqa: F401  (bundle-mandated import)
import ui_style  # noqa: F401  (bundle-mandated import)


COMPONENTS = {
    "comp-alpha": ("alpha", "R-ALPHA-001", "AC-ALPHA-001"),
    "comp-beta": ("beta", "R-BETA-001", "AC-BETA-001"),
    "comp-gamma": ("gamma", "R-GAMMA-001", "AC-GAMMA-001"),
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def opt_field(value, name, default=None):
    if isinstance(value, dict):
        return value.get(name, default)
    return getattr(value, name, default)


FAKE_CHECKER_BODY = '''
import hashlib
import json
from pathlib import Path


def _log(line):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\\n")


def _find_id(args, kwargs):
    for key in ("component_id", "component"):
        if key in kwargs and isinstance(kwargs[key], str):
            return kwargs[key]
    for value in list(args) + list(kwargs.values()):
        if isinstance(value, str) and value.startswith("comp-"):
            return value
        if isinstance(value, dict) and isinstance(value.get("component_id"), str):
            return value["component_id"]
        cid = getattr(value, "component_id", None)
        if isinstance(cid, str):
            return cid
    return None


def _find_root(args, kwargs):
    if "repo_root" in kwargs and kwargs["repo_root"] is not None:
        return Path(kwargs["repo_root"])
    for value in list(args) + list(kwargs.values()):
        if isinstance(value, Path):
            return value
    return Path(REPO)


def _slug(component_id):
    return component_id[len("comp-"):] if component_id.startswith("comp-") else component_id


def _key(root, component_id):
    spec_dir = Path(root) / "specs" / "components" / _slug(component_id)
    digest = hashlib.sha256()
    for path in sorted(p for p in spec_dir.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(spec_dir)).encode("utf-8"))
        digest.update(b"\\0")
        digest.update(path.read_bytes())
        digest.update(b"\\0")
    return "sha256:" + digest.hexdigest()


def current_sealed_key(*args, **kwargs):
    _log("current_sealed_key " + str(_find_id(args, kwargs)))
    return None


def current_provenance_key(*args, **kwargs):
    cid = _find_id(args, kwargs)
    root = _find_root(args, kwargs)
    _log("current_provenance_key " + str(cid))
    return _key(root, cid)


def _result(cid, root):
    key = _key(root, cid)
    manifest_path = Path(root) / "gen" / _slug(cid) / ".provenance.json"
    manifest = None
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest is not None and manifest.get("spec_bundle_hash") == key:
        _log("check_provenance " + cid + " hit")
        return {
            "component_id": cid,
            "hit": True,
            "provenance_key": key,
            "miss_reason": None,
            "manifest": manifest,
            "verification_report": manifest.get("verification_report"),
            "license_scan": {"blocked": False, "findings": []},
            "secret_scan": {"flagged": False, "matches": []},
        }
    reason = "no manifest" if manifest is None else "spec bundle hash changed"
    _log("check_provenance " + cid + " miss")
    return {
        "component_id": cid,
        "hit": False,
        "provenance_key": key,
        "miss_reason": reason,
        "manifest": manifest,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }


def check_provenance(*args, **kwargs):
    return _result(_find_id(args, kwargs), _find_root(args, kwargs))


def check_sealed_provenance(*args, **kwargs):
    cid = _find_id(args, kwargs)
    _log("check_sealed_provenance " + str(cid))
    return {
        "component_id": cid,
        "hit": False,
        "provenance_key": None,
        "miss_reason": "not sealed",
        "manifest": None,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
'''


FAKE_SCANNER_BODY = '''

def scan(repo_root):
    return {"flagged": False, "matches": []}
'''


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _spec_key(repo_root, component_id):
    slug = COMPONENTS[component_id][0]
    spec_dir = repo_root / "specs" / "components" / slug
    digest = hashlib.sha256()
    for path in sorted(p for p in spec_dir.rglob("*") if p.is_file()):
        digest.update(str(path.relative_to(spec_dir)).encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return "sha256:" + digest.hexdigest()


def _build_corpus(repo_root):
    for cid, (slug, rid, acid) in COMPONENTS.items():
        base = repo_root / "specs" / "components" / slug
        _write(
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
        _write(
            base / "requirements" / (rid + ".md"),
            "# " + rid + "\n\nThe component does its one thing.\n",
        )
        _write(
            base / "acceptance" / (acid + ".md"),
            "# " + acid + "\n\nCovers: " + rid + "\n\nGiven x When y Then z.\n",
        )
        _write(base / "constraints.md", "# Constraints\n\nNone.\n")
    graph = {
        "nodes": [{"id": cid, "kind": "component"} for cid in sorted(COMPONENTS)],
        "edges": [],
    }
    _write(repo_root / "verification" / "corpus-graph.json", json.dumps(graph, indent=2))


def _install_fakes(repo_root, log_path):
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        "REPO = " + repr(str(repo_root)) + "\n"
        + "LOG = " + repr(str(log_path)) + "\n"
        + FAKE_CHECKER_BODY,
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        FAKE_SCANNER_BODY,
    )


def _verification(component_id, overall):
    rid = COMPONENTS[component_id][1]
    result = "pass" if overall == "pass" else "fail"
    criterion = {"covers": rid, "result": result}
    if result == "fail":
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": component_id,
        "overall": overall,
        "requirement_results": {rid: result},
        "criteria": [criterion],
    }


def _generation(component_id):
    return {
        "component_id": component_id,
        "files": [],
        "model": "anthropic:claude-opus-5-5",
        "model_call_error": None,
    }


def _simulate_generate(repo_root, component_id, passes):
    """Stand in for one `hotdocs generate <component_id>` run."""
    key = _spec_key(repo_root, component_id)
    verification = _verification(component_id, "pass" if passes else "fail")
    provenance_tracker.write_attempt_record(
        component_id, _generation(component_id), verification, key, repo_root
    )
    manifest_path = repo_root / "gen" / COMPONENTS[component_id][0] / ".provenance.json"
    if passes:
        _write(
            manifest_path,
            json.dumps(
                {
                    "component_id": component_id,
                    "spec_bundle_hash": key,
                    "verification_report": verification,
                },
                indent=2,
            ),
        )
    return manifest_path


def _is_passing_hit(result):
    if not field(result, "hit"):
        return False
    report = opt_field(result, "verification_report")
    return report is not None and field(report, "overall") == "pass"


def test_cs_merge_visibility_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "checker-calls.log"
    _build_corpus(repo_root)
    _install_fakes(repo_root, log_path)

    # One change touching all three: alpha and beta generate and verify,
    # gamma fails verification. Its CLI output is never kept.
    alpha_manifest = _simulate_generate(repo_root, "comp-alpha", passes=True)
    beta_manifest = _simulate_generate(repo_root, "comp-beta", passes=True)
    _simulate_generate(repo_root, "comp-gamma", passes=False)
    alpha_before = alpha_manifest.read_bytes()
    beta_before = beta_manifest.read_bytes()

    # First query.
    first = provenance_tracker.check_readiness(repo_root)
    comps = field(first, "components")
    for cid in COMPONENTS:
        assert cid in comps, (cid, list(comps))
    assert _is_passing_hit(comps["comp-alpha"])
    assert _is_passing_hit(comps["comp-beta"])
    assert not _is_passing_hit(comps["comp-gamma"])
    assert field(first, "ready") is False
    reasons = list(field(first, "not_ready_reasons"))
    gamma_reasons = [r for r in reasons if "comp-gamma" in r]
    assert gamma_reasons, reasons
    assert all(r.strip() != "comp-gamma" for r in gamma_reasons), gamma_reasons
    assert not any("comp-alpha" in r for r in reasons), reasons
    assert not any("comp-beta" in r for r in reasons), reasons
    # Why gamma failed is recoverable from tracking data alone.
    assert provenance_tracker.last_requirement_failures("comp-gamma", repo_root) == [
        "R-GAMMA-001"
    ]

    # Fix gamma's spec and regenerate only gamma.
    req = repo_root / "specs" / "components" / "gamma" / "requirements" / "R-GAMMA-001.md"
    req.write_text(
        "# R-GAMMA-001\n\nThe component does its one thing, clarified.\n",
        encoding="utf-8",
    )
    _simulate_generate(repo_root, "comp-gamma", passes=True)

    log_path.write_text("", encoding="utf-8")

    # Second query.
    second = provenance_tracker.check_readiness(repo_root)
    comps2 = field(second, "components")
    for cid in COMPONENTS:
        assert cid in comps2, (cid, list(comps2))
    assert _is_passing_hit(comps2["comp-alpha"])
    assert _is_passing_hit(comps2["comp-beta"])
    assert _is_passing_hit(comps2["comp-gamma"])
    reasons2 = list(field(second, "not_ready_reasons"))
    for cid in COMPONENTS:
        assert not any(cid in r for r in reasons2), reasons2
    assert field(second, "ready") is True, reasons2

    # alpha and beta were provenance hits, never regenerated.
    assert alpha_manifest.read_bytes() == alpha_before
    assert beta_manifest.read_bytes() == beta_before
    attempts_root = repo_root / ".hotdocs" / "attempts"
    assert len(list((attempts_root / "comp-alpha").glob("*.json"))) == 1
    assert len(list((attempts_root / "comp-beta").glob("*.json"))) == 1
    assert len(list((attempts_root / "comp-gamma").glob("*.json"))) == 2

    calls = log_path.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-alpha hit" in calls, calls
    assert "check_provenance comp-beta hit" in calls, calls
    assert "check_provenance comp-gamma hit" in calls, calls
    assert "check_provenance comp-gamma miss" not in calls, calls