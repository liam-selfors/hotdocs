# hotdocs-criterion: sha256:8cce5fae2d3d208ba18af875df990ff3746975bf68223f1f63aae3ac38a3a605
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64
_MISSING = object()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def call_count(log_path):
    log_path = Path(log_path)
    if not log_path.exists():
        return 0
    return len([line for line in log_path.read_text().splitlines() if line.strip()])


def python_adapter_source(log_path, ok=True, reason=""):
    result = {
        "ok": ok,
        "reason": reason,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python" if ok else None,
    }
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + "KIND = " + repr("python") + "\n"
        + "\n"
        + "def guidance():\n"
        + "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        + "\n"
        + "def provision(repo_root):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write('provision\\n')\n"
        + "    return " + repr(result) + "\n"
    )


def fake_adapter_source(log_path, ok=True, reason=""):
    result = {
        "ok": ok,
        "reason": reason,
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + "KIND = " + repr("fake") + "\n"
        + "\n"
        + "def guidance():\n"
        + "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        + "\n"
        + "def provision(repo_root):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write('provision\\n')\n"
        + "    return " + repr(result) + "\n"
    )


def component_md_text(assets_line="[fake:static/a.fake]", sealed=False):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/foo/")
    if assets_line is not None:
        lines.append("assets: " + assets_line)
    lines.append("---")
    lines.append("")
    lines.append("# Foo")
    lines.append("")
    return "\n".join(lines)


def plant_stand_ins(repo, log_dir):
    calls_log = str(log_dir / "dep_calls.log")

    assembler = (
        "LOG = " + repr(calls_log) + "\n"
        + "\n"
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "\n"
        + "class _Bundle:\n"
        + "    def __init__(self, **kw):\n"
        + "        self.__dict__.update(kw)\n"
        + "    def __getitem__(self, key):\n"
        + "        return self.__dict__[key]\n"
        + "    def get(self, key, default=None):\n"
        + "        return self.__dict__.get(key, default)\n"
        + "    def keys(self):\n"
        + "        return self.__dict__.keys()\n"
        + "\n"
        + "def assemble(component_id, repo_root=None, mode='cold'):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write('assemble\\n')\n"
        + "    return _Bundle(\n"
        + "        component_id=component_id,\n"
        + "        spec_bundle_hash=" + repr("sha256:abc") + ",\n"
        + "        spec='', interface='', constraints='',\n"
        + "        dependency_interfaces={}, dependency_context={}, dependency_usage={},\n"
        + "        vars={}, glossary='', hint_code=None,\n"
        + "        spec_bundle_parts=" + repr({"spec": "sha256:abc", "dependency_code": "sha256:abc"}) + ",\n"
        + "    )\n"
        + "\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    raise PreconditionFailure('not used')\n"
    )
    write(repo / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", assembler)

    write(
        repo / "pipeline" / "criterion-compiler" / "criterion_compiler.py",
        "GATE_VERSION = " + repr("cc@1") + "\n",
    )
    write(
        repo / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = " + repr("ta@1") + "\n",
    )
    write(
        repo / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "GATE_VERSION = " + repr("vo@1") + "\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n",
    )
    write(
        repo / "gen" / "license-scanner" / "license_scanner.py",
        "LOG = " + repr(calls_log) + "\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr("ls@1") + "\n"
        + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write('license scan\\n')\n"
        + "    return " + repr({
            "component_id": "comp-foo", "gate_version": "ls@1", "evaluated": False,
            "reason": "no-reference-corpus", "similarity_score": None,
            "block_threshold": None, "blocked": False, "matches": [],
            "notified": False, "notification_delivery_error": None, "cache_hit": False,
        }) + "\n",
    )
    write(
        repo / "gen" / "secret-scanner" / "secret_scanner.py",
        "LOG = " + repr(calls_log) + "\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return " + repr("ss@1") + "\n"
        + "\n"
        + "def scan(repo_root):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write('secret scan\\n')\n"
        + "    return " + repr({
            "scope": "full", "gate_version": "ss@1", "flagged": False, "matches": [],
            "allowed": [], "digests": [], "unused_allowlist_entries": [],
            "notified": False, "notification_delivery_error": None, "cache_hit": False,
        }) + "\n",
    )
    write(
        repo / "gen" / "generator" / "generator.py",
        "GATE_VERSION = " + repr("gen@3") + "\n"
        + "PROMPT_VERSION = " + repr("v11") + "\n",
    )


def build(tmp_path, assets_line="[fake:static/a.fake]", sealed=False):
    repo = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    repo.mkdir()
    log_dir.mkdir()
    logs = {"python": log_dir / "python.log", "fake": log_dir / "fake.log"}

    write(repo / "gen" / "kind-python" / "kind_python.py", python_adapter_source(logs["python"]))
    write(repo / "specs" / "architecture" / "asset-kind-fake.md", "# Asset kind fake\n\nFixed definition text.\n")
    write(repo / "gen" / "kind-fake" / "kind_fake.py", fake_adapter_source(logs["fake"]))
    write(
        repo / "specs" / "components" / "foo" / "component.md",
        component_md_text(assets_line=assets_line, sealed=sealed),
    )
    plant_stand_ins(repo, log_dir)
    return repo, logs


def expected_p(repo):
    return {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(repo / "gen" / "kind-python" / "kind_python.py"),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }


def expected_e(repo):
    return [
        expected_p(repo),
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(repo / "specs" / "architecture" / "asset-kind-fake.md"),
            "adapter_sha256": sha(repo / "gen" / "kind-fake" / "kind_fake.py"),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]


def write_manifest(repo, spec_bundle_hash, assets=_MISSING):
    data = {
        "spec_bundle_hash": spec_bundle_hash,
        "spec_bundle_parts": None,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "drivers": [],
        "code_files": {},
    }
    if assets is not _MISSING:
        data["assets"] = assets
    text = json.dumps(data, indent=2)
    write(repo / "gen" / "foo" / ".provenance.json", text)
    write(repo / "verification" / "foo" / ".provenance.json", text)


def check(repo):
    return provenance_checker.check_provenance("comp-foo", "H", {}, repo)


def test_current_provenance_key_assets_is_exactly_e(tmp_path):
    repo, logs = build(tmp_path)
    key = provenance_checker.current_provenance_key("comp-foo", repo)
    assert field(key, "assets") == expected_e(repo)


def test_manifest_with_e_is_a_hit(tmp_path):
    repo, logs = build(tmp_path)
    write_manifest(repo, "H", expected_e(repo))
    result = check(repo)
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_definition_changed_after_manifest_misses_assets_differ(tmp_path):
    repo, logs = build(tmp_path)
    write_manifest(repo, "H", expected_e(repo))
    write(repo / "specs" / "architecture" / "asset-kind-fake.md", "# Asset kind fake\n\nChanged definition text.\n")
    result = check(repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_fake_provision_not_ok_is_environment_unavailable(tmp_path):
    repo, logs = build(tmp_path)
    write(
        repo / "gen" / "kind-fake" / "kind_fake.py",
        fake_adapter_source(logs["fake"], ok=False, reason="fake needs fakec >= 2"),
    )
    write_manifest(repo, "H", expected_e(repo))
    result = check(repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == "fake needs fakec >= 2"


def test_unknown_kind_is_environment_error(tmp_path):
    repo, logs = build(tmp_path, assets_line="[nokind:static/b.x]")
    write_manifest(repo, "H", [expected_p(repo)])
    result = check(repo)
    assert field(result, "hit") is False
    assert field(result, "environment_error") == "unknown asset kind: nokind"


def test_python_provision_not_ok_stops_before_fake(tmp_path):
    repo, logs = build(tmp_path)
    reason = "python environment: requirements.lock does not pin pytest"
    write(
        repo / "gen" / "kind-python" / "kind_python.py",
        python_adapter_source(logs["python"], ok=False, reason=reason),
    )
    write_manifest(repo, "H", expected_e(repo))
    result = check(repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment unavailable"
    assert field(result, "environment_error") == reason
    assert call_count(logs["fake"]) == 0


def test_component_md_removed_assets_is_p_only(tmp_path):
    repo, logs = build(tmp_path)
    (repo / "specs" / "components" / "foo" / "component.md").unlink()
    p = expected_p(repo)
    key = provenance_checker.current_provenance_key("comp-foo", repo)
    assert field(key, "assets") == [p]

    write_manifest(repo, "H", [p])
    result = check(repo)
    assert field(result, "hit") is True
    assert field(result, "reason") is None


def test_sealed_component_assets_empty_and_no_provision(tmp_path):
    repo, logs = build(tmp_path, sealed=True)
    key = provenance_checker.current_provenance_key("comp-foo", repo)
    assert field(key, "assets") == []
    assert call_count(logs["python"]) == 0
    assert call_count(logs["fake"]) == 0


@pytest.mark.parametrize("assets", [_MISSING, None], ids=["no-assets-field", "assets-null"])
@pytest.mark.parametrize("remove_component", [False, True], ids=["with-component", "component-removed"])
def test_manifest_without_assets_misses_assets_differ(tmp_path, assets, remove_component):
    repo, logs = build(tmp_path)
    if remove_component:
        (repo / "specs" / "components" / "foo" / "component.md").unlink()
    write_manifest(repo, "H", assets)
    result = check(repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "assets differ"


def test_other_spec_bundle_hash_calls_no_provision(tmp_path):
    repo, logs = build(tmp_path)
    write_manifest(repo, "OTHER", expected_e(repo))
    result = check(repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert call_count(logs["python"]) == 0
    assert call_count(logs["fake"]) == 0