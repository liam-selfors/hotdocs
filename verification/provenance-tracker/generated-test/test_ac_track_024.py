# hotdocs-criterion: sha256:b5a8151efa0f75ce9a4ae2066e2985930ae22967797178a76b77a42a89344937
import json
from pathlib import Path

import provenance_tracker


ENV_ERROR = "container-policy environment: podman is not running"
DASH = " \u2014 "


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PROVENANCE_CHECKER_BODY = '''

def _cfg():
    with open(CONFIG, encoding="utf-8") as f:
        return json.load(f)


class _Key:
    def __init__(self, indirect_code, testing_hash):
        self.spec_bundle_hash = "sha256:h"
        self.spec_bundle_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
        self.gate_versions = {"verifier": "v@1"}
        self.assets = []
        self.drivers = []
        self.indirect_code = dict(indirect_code)
        self.testing_hash = testing_hash


def _log(line):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\\n")


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key " + component_id)
    return None


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key " + component_id)
    c = _cfg()["components"][component_id]
    return _Key(c["indirect_code"], "sha256:e")


def _v(component_id, overall):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def _l(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance " + component_id)
    c = _cfg()["components"][component_id]
    result = {
        "hit": bool(c["hit"]),
        "reason": None,
        "verification_report": _v(component_id, c["overall"]),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    if not c["hit"]:
        result["reason"] = c["reason"]
        if "environment_error" in c:
            result["environment_error"] = c["environment_error"]
        else:
            del result["environment_error"]
    return result


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance " + component_id)
    return {
        "hit": False,
        "sealed": False,
        "reason": "not_sealed",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "owners": None,
        "source_hash": None,
        "written_at": None,
    }
'''


VERIFIER_BODY = '''

def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(component_id + "\\n")
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }
'''


SECRET_BODY = '''

def scan(repo_root):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(str(repo_root) + "\\n")
    return {"flagged": False, "matches": []}
'''


ASSEMBLER_BODY = '''

def criterion_headers(component_id, repo_root):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(component_id + "\\n")
    return {}
'''


def _write_module(repo_root, slug, header, body):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(header + body, encoding="utf-8")


def _build(tmp_path, components, config):
    """components: slug -> depends_on list of full ids; config: id -> behavior."""
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo_root.mkdir()
    logs.mkdir()

    for slug, deps in components.items():
        cdir = repo_root / "specs" / "components" / slug
        cdir.mkdir(parents=True)
        text = (
            "---\n"
            "id: comp-" + slug + "\n"
            "title: " + slug.capitalize() + "\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "depends_on: [" + ", ".join(deps) + "]\n"
            "---\n"
            "\n"
            "# " + slug.capitalize() + "\n"
        )
        (cdir / "component.md").write_text(text, encoding="utf-8")

        manifest = {
            "component_id": "comp-" + slug,
            "indirect_code": config["comp-" + slug]["manifest_indirect_code"],
            "testing_hash": "sha256:e",
        }
        gdir = repo_root / "gen" / slug
        gdir.mkdir(parents=True, exist_ok=True)
        (gdir / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")

    config_path = logs / "checker_config.json"
    config_path.write_text(json.dumps({"components": config}), encoding="utf-8")

    checker_log = logs / "checker.log"
    verify_log = logs / "verify.log"
    secret_log = logs / "secret.log"
    headers_log = logs / "headers.log"

    _write_module(
        repo_root,
        "provenance-checker",
        "import json\nCONFIG = " + repr(str(config_path)) + "\nLOG = " + repr(str(checker_log)) + "\n",
        PROVENANCE_CHECKER_BODY,
    )
    _write_module(
        repo_root,
        "verifier-orchestrator",
        "LOG = " + repr(str(verify_log)) + "\n",
        VERIFIER_BODY,
    )
    _write_module(
        repo_root,
        "secret-scanner",
        "LOG = " + repr(str(secret_log)) + "\n",
        SECRET_BODY,
    )
    _write_module(
        repo_root,
        "spec-bundle-assembler",
        "LOG = " + repr(str(headers_log)) + "\n",
        ASSEMBLER_BODY,
    )
    return repo_root, verify_log


def _foo_env_unavailable(overall="pass", with_error=True, key_indirect=None):
    c = {
        "hit": False,
        "reason": "environment unavailable",
        "overall": overall,
        "indirect_code": key_indirect if key_indirect is not None else {},
        "manifest_indirect_code": {},
    }
    if with_error:
        c["environment_error"] = ENV_ERROR
    return c


def _passing_hit():
    return {
        "hit": True,
        "reason": None,
        "overall": "pass",
        "indirect_code": {},
        "manifest_indirect_code": {},
    }


def _read_lines(path):
    if not Path(path).exists():
        return []
    return [l for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_env_unavailable_ready_gets_note(tmp_path):
    repo_root, verify_log = _build(
        tmp_path, {"foo": []}, {"comp-foo": _foo_env_unavailable()}
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert list(field(report, "not_ready_reasons")) == []
    assert field(report, "ready") is True
    assert list(field(report, "notes")) == [
        "comp-foo: ready, environment not rechecked here (" + ENV_ERROR + ")"
    ]
    assert _read_lines(verify_log) == []


def test_env_unavailable_missing_error_uses_unknown_error(tmp_path):
    repo_root, _ = _build(
        tmp_path, {"foo": []}, {"comp-foo": _foo_env_unavailable(with_error=False)}
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert list(field(report, "not_ready_reasons")) == []
    assert field(report, "ready") is True
    assert list(field(report, "notes")) == [
        "comp-foo: ready, environment not rechecked here (unknown error)"
    ]


def test_env_unavailable_failing_report_is_not_ready(tmp_path):
    repo_root, _ = _build(
        tmp_path, {"foo": []}, {"comp-foo": _foo_env_unavailable(overall="fail")}
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    assert len(reasons) == 1
    assert reasons[0].startswith("comp-foo: ")
    assert list(field(report, "notes")) == []


def test_env_unavailable_would_rerun_is_not_run_and_not_ready(tmp_path):
    config = {
        "comp-foo": _foo_env_unavailable(key_indirect={"bar": "sha256:1"}),
        "comp-mid": _passing_hit(),
        "comp-bar": _passing_hit(),
    }
    repo_root, verify_log = _build(
        tmp_path,
        {"foo": ["comp-mid"], "mid": ["comp-bar"], "bar": []},
        config,
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert _read_lines(verify_log) == []
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment unavailable (" + ENV_ERROR + ")" + DASH
        + "bar, reached through mid, changed its code since the record, "
        "and its tests can't run again here; "
        "run hotdocs verify again once the environment works"
    ]