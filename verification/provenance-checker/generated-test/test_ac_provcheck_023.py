# hotdocs-criterion: sha256:98a013625372bac4e0953bb12fc9d968dd27bd7b098a46fd3beef5e1dc2da1c4
"""AC-PROVCHECK-023: a changed depends_on set is reported as `depends_on changed`
before `spec_bundle_hash differs` (R-PROVCHECK-016, D454)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64
GATES = {"verifier": "v@1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def python_adapter_source():
    result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(result) + "\n"
    )


def fake_adapter_source():
    result = {
        "ok": True,
        "reason": "",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    return (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(result) + "\n"
    )


def component_md(depends_on, reworded=False):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "assets: [fake:static/a.fake]\n"
        "depends_on: [" + ", ".join(depends_on) + "]\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "Foo does foo things.\n"
    )
    if reworded:
        text += "\n# Foo, reworded\n"
    return text


def write_manifest(repo_root, assets, depends_on):
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": "generator@3.0.0+v11",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": dict(GATES),
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
        "code_files": {},
        "depends_on": sorted(depends_on),
    }
    data = json.dumps(manifest, indent=2, sort_keys=True)
    write(repo_root / "gen" / "foo" / ".provenance.json", data)
    write(repo_root / "verification" / "foo" / ".provenance.json", data)


def build_repo(tmp_path, monkeypatch, manifest_depends_on):
    base = Path(tmp_path).resolve()
    repo_root = base / "repo"
    repo_root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(repo_root.parent))

    py_adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(py_adapter, python_adapter_source())
    fake_def = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    write(fake_def, "# Asset kind fake\n\nA fixed definition.\n")
    fake_adapter = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    write(fake_adapter, fake_adapter_source())

    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md(["comp-bar"]),
    )

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_of(py_adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    fake_entry = {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": sha_of(fake_def),
        "adapter_sha256": sha_of(fake_adapter),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
    write_manifest(repo_root, [p_entry, fake_entry], manifest_depends_on)
    return repo_root


def call(repo_root):
    return provenance_checker.check_provenance("comp-foo", H2, dict(GATES), repo_root)


def test_changed_depends_on_is_depends_on_changed(tmp_path, monkeypatch):
    repo_root = build_repo(tmp_path, monkeypatch, ["comp-bar"])
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md(["comp-baz"]),
    )

    result = call(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "depends_on changed"
    assert list(field(result, "notes")) == []


def test_unchanged_depends_on_with_reworded_prose_is_hash_differs(tmp_path, monkeypatch):
    repo_root = build_repo(tmp_path, monkeypatch, ["comp-bar"])
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md(["comp-bar"], reworded=True),
    )

    result = call(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert list(field(result, "notes")) == []


def test_manifest_recording_new_depends_on_is_hash_differs(tmp_path, monkeypatch):
    repo_root = build_repo(tmp_path, monkeypatch, ["comp-baz"])
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md(["comp-baz"], reworded=True),
    )

    result = call(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert list(field(result, "notes")) == []