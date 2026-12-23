# hotdocs-criterion: sha256:00e5d977c9d13d78081f33c04f4b8a1886a8dc39bd3b4eff09d1d519fdb4c9bc
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


H = "sha256:" + "1" * 64
H2 = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(depends_on, extra_body=""):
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
    )
    if extra_body:
        text += "\n" + extra_body + "\n"
    return text


def write_component(repo_root, depends_on, extra_body=""):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        component_md(depends_on, extra_body),
    )


def write_manifest(repo_root, assets, depends_on):
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {"verifier": "v@1"},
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


@pytest.fixture
def repo(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(repo_root.parent))

    python_src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )
    kind_python = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(kind_python, python_src)

    definition = repo_root / "specs" / "architecture" / "asset-kind-fake.md"
    write(definition, "# Asset kind fake\n\nA fixed fake definition.\n")

    fake_src = (
        "KIND = " + repr("fake") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "G.", "test_author": "T."}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }) + "\n"
    )
    kind_fake = repo_root / "gen" / "kind-fake" / "kind_fake.py"
    write(kind_fake, fake_src)

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha(kind_python),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    E = [
        P,
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": sha(definition),
            "adapter_sha256": sha(kind_fake),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        },
    ]

    write_component(repo_root, ["comp-bar"])
    write_manifest(repo_root, E, ["comp-bar"])
    return repo_root, E


def call(repo_root):
    return provenance_checker.check_provenance(
        "comp-foo", H2, {"verifier": "v@1"}, repo_root
    )


def test_changed_depends_on_is_depends_on_changed(repo):
    repo_root, _E = repo
    write_component(repo_root, ["comp-baz"])

    result = call(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "depends_on changed"
    assert list(field(result, "notes")) == []


def test_reworded_prose_same_depends_on_is_spec_hash_differs(repo):
    repo_root, _E = repo
    write_component(repo_root, ["comp-bar"], extra_body="# Foo, reworded")

    result = call(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert list(field(result, "notes")) == []


def test_manifest_written_after_change_is_spec_hash_differs(repo):
    repo_root, E = repo
    write_manifest(repo_root, E, ["comp-baz"])
    write_component(repo_root, ["comp-baz"], extra_body="# Foo, reworded")

    result = call(repo_root)

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert list(field(result, "notes")) == []