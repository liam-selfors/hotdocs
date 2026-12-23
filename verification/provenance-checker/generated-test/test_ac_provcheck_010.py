# hotdocs-criterion: sha256:3ab507affabd040c0f29a904991c1d398765272af805ae2deba88cfb8e94b6e7
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    guidance_result = {"generator": "", "test_author": ""}
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance_result) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    _write(path, source)
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _plant_component(repo_root):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", text)


def _plant_manifest(repo_root, pa):
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest = {
        "spec_bundle_hash": "sha256:0a1b",
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {"license_scanner": "1"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {
            "component_id": "comp-foo",
            "criteria": [],
            "overall": "pass",
        },
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
        "code_files": {},
    }
    text = json.dumps(manifest, indent=2)
    _write(repo_root / "gen" / "foo" / ".provenance.json", text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", text)


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    pa = _plant_python_adapter(root)
    _plant_component(root)
    _plant_manifest(root, pa)
    return root


def test_json_hit_with_equals_form(repo_root, capsys):
    argv = [
        "check",
        "comp-foo",
        "--spec-bundle-hash=sha256:0a1b",
        "--gate-versions=" + json.dumps({"license_scanner": "1"}),
        "--repo-root=" + str(repo_root),
        "--format=json",
    ]
    code = provenance_checker.main(argv)
    out = capsys.readouterr().out
    assert code == 0, out
    result = json.loads(out)
    assert field(result, "hit") is True


def test_text_miss_with_separate_value_form(repo_root, capsys):
    argv = [
        "check",
        "comp-foo",
        "--spec-bundle-hash",
        "sha256:ffff",
        "--gate-versions",
        json.dumps({"license_scanner": "1"}),
        "--repo-root",
        str(repo_root),
        "--format",
        "text",
    ]
    code = provenance_checker.main(argv)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "miss" in out


def _usage_cases(root):
    gv = "--gate-versions=" + json.dumps({"license_scanner": "1"})
    rr = "--repo-root=" + root
    return {
        "missing-spec-bundle-hash": ["check", "comp-foo", gv, rr, "--format=json"],
        "hash-without-prefix": [
            "check", "comp-foo", "--spec-bundle-hash=0a1b", gv, rr, "--format=json",
        ],
        "gate-versions-not-object": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b",
            "--gate-versions", "[1]", rr, "--format=json",
        ],
        "bogus-format": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", gv, rr, "--format=bogus",
        ],
        "unknown-argument": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", gv, rr,
            "--format=json", "--hotdocs-smoke-unknown",
        ],
        "repo-root-last-without-value": [
            "check", "comp-foo", "--spec-bundle-hash=sha256:0a1b", gv,
            "--format=json", "--repo-root",
        ],
    }


@pytest.mark.parametrize(
    "case",
    [
        "missing-spec-bundle-hash",
        "hash-without-prefix",
        "gate-versions-not-object",
        "bogus-format",
        "unknown-argument",
        "repo-root-last-without-value",
    ],
)
def test_usage_errors_return_2(repo_root, capsys, case):
    argv = _usage_cases(str(repo_root))[case]
    code = provenance_checker.main(argv)
    capsys.readouterr()
    assert code == 2