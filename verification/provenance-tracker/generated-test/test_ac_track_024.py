# hotdocs-criterion: sha256:15e1d7cba4668f25db289d7a44a4e77d5caed17448af686b1f7480b2b6957639
"""AC-TRACK-024: a non-sealed component whose check_provenance misses with
reason `environment unavailable` is judged as a hit would be (R-TRACK-024)."""

import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"
ENV_ERR = "container-policy environment: podman is not running"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(component_id, overall="pass"):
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


def make_l(component_id):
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


def make_s():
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


def make_hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(component_id),
        "license_scan": make_l(component_id),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def make_env_unavailable(component_id, overall="pass", with_error=True):
    result = {
        "hit": False,
        "reason": "environment unavailable",
        "verification_report": make_v(component_id, overall),
        "license_scan": make_l(component_id),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": ENV_ERR,
        "code_changes": [],
        "notes": [],
    }
    if not with_error:
        del result["environment_error"]
    return result


def write_component(repo_root, slug, depends_on):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: [" + ", ".join(depends_on) + "]\n"
        "---\n"
        "\n"
        "# " + slug + "\n"
    )
    (d / "component.md").write_text(text, encoding="utf-8")


def write_manifest(repo_root, slug, indirect_code, testing_hash):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / ".provenance.json").write_text(
        json.dumps({"indirect_code": indirect_code, "testing_hash": testing_hash}),
        encoding="utf-8",
    )


def write_module(repo_root, slug, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source, encoding="utf-8")


def build_repo(tmp_path, components, results, indirect):
    """components: {slug: depends_on list}; results: {comp-id: result dict};
    indirect: {comp-id: key indirect_code}."""
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    verify_log = logs / "verify.log"
    headers_log = logs / "headers.log"
    scan_log = logs / "scan.log"

    for slug, deps in components.items():
        write_component(repo_root, slug, deps)

    checker_src = (
        "import copy\n"
        "RESULTS = " + repr(results) + "\n"
        "INDIRECT = " + repr(indirect) + "\n"
        "\n"
        "class Key:\n"
        "    def __init__(self, indirect_code):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = indirect_code\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return Key(dict(INDIRECT.get(component_id, {})))\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return copy.deepcopy(RESULTS[component_id])\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    write_module(repo_root, "provenance-checker", checker_src)

    scanner_src = (
        "SCAN_LOG = " + repr(str(scan_log)) + "\n"
        "S = " + repr(make_s()) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(SCAN_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return dict(S)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )
    write_module(repo_root, "secret-scanner", scanner_src)

    verifier_src = (
        "VERIFY_LOG = " + repr(str(verify_log)) + "\n"
        "V = " + repr(make_v("comp-x")) + "\n"
        "GATE_VERSION = 'v@1'\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(VERIFY_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(component_id + '\\n')\n"
        "    report = dict(V)\n"
        "    report['component_id'] = component_id\n"
        "    return report\n"
    )
    write_module(repo_root, "verifier-orchestrator", verifier_src)

    assembler_src = (
        "HEADERS_LOG = " + repr(str(headers_log)) + "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    with open(HEADERS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(component_id + '\\n')\n"
        "    return {}\n"
    )
    write_module(repo_root, "spec-bundle-assembler", assembler_src)

    return repo_root, verify_log, headers_log


def single_foo_repo(tmp_path, result):
    repo_root, verify_log, headers_log = build_repo(
        tmp_path,
        {"foo": []},
        {"comp-foo": result},
        {"comp-foo": {}},
    )
    write_manifest(repo_root, "foo", {}, "sha256:e")
    return repo_root, verify_log, headers_log


def test_env_unavailable_passing_is_ready_with_note(tmp_path):
    repo_root, verify_log, headers_log = single_foo_repo(
        tmp_path, make_env_unavailable("comp-foo")
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert list(field(report, "not_ready_reasons")) == []
    assert field(report, "ready") is True
    assert list(field(report, "notes")) == [
        "comp-foo: ready, environment not rechecked here (" + ENV_ERR + ")"
    ]
    assert not headers_log.exists()


def test_env_unavailable_missing_error_uses_unknown_error(tmp_path):
    repo_root, _, _ = single_foo_repo(
        tmp_path, make_env_unavailable("comp-foo", with_error=False)
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert list(field(report, "notes")) == [
        "comp-foo: ready, environment not rechecked here (unknown error)"
    ]


def test_env_unavailable_failing_report_is_not_ready(tmp_path):
    repo_root, _, _ = single_foo_repo(
        tmp_path, make_env_unavailable("comp-foo", overall="fail")
    )
    report = provenance_tracker.check_readiness(repo_root)
    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    assert len(reasons) == 1
    assert reasons[0].startswith("comp-foo: ")
    assert list(field(report, "notes")) == []


def test_env_unavailable_would_rerun_is_not_run_and_not_ready(tmp_path):
    repo_root, verify_log, _ = build_repo(
        tmp_path,
        {"foo": ["comp-mid"], "mid": ["comp-bar"], "bar": []},
        {
            "comp-foo": make_env_unavailable("comp-foo"),
            "comp-mid": make_hit("comp-mid"),
            "comp-bar": make_hit("comp-bar"),
        },
        {
            "comp-foo": {"bar": "sha256:1"},
            "comp-mid": {},
            "comp-bar": {},
        },
    )
    write_manifest(repo_root, "foo", {}, "sha256:e")
    write_manifest(repo_root, "mid", {}, "sha256:e")
    write_manifest(repo_root, "bar", {}, "sha256:e")

    report = provenance_tracker.check_readiness(repo_root)

    assert not verify_log.exists() or verify_log.read_text(encoding="utf-8") == ""
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment unavailable (" + ENV_ERR + ") " + DASH
        + " bar, reached through mid, changed its code since the record, "
        "and its tests can't run again here; run hotdocs verify again once "
        "the environment works"
    ]