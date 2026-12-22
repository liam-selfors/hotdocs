# hotdocs-criterion: sha256:398028c9445a63ef742abce837b9de639411b041980ecd7acf86c4711296d3cd
import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


H = "sha256:" + "1" * 64
PK = "sha256:" + "a" * 64


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\n"
        "        'ok': True,\n"
        "        'reason': '',\n"
        "        'versions': {'python': '3.12.4', 'packages': " + repr(PK) + "},\n"
        "        'lockfile_sha256': None,\n"
        "        'interpreter': '/fake/python',\n"
        "    }\n"
    )
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(path, source)
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _plant_component(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
    )


def _manifest(pa):
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    return {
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
        "gate_versions": {"license_scanner": "1.0.0"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
    }


def test_gate_versions_mismatch_is_miss_even_when_spec_bundle_hash_matches(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    pa = _plant_python_adapter(repo_root)
    _plant_component(repo_root)

    text = json.dumps(_manifest(pa), indent=2)
    _write(repo_root / "gen" / "foo" / ".provenance.json", text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", text)

    result = provenance_checker.check_provenance(
        "comp-foo", H, {"license_scanner": "2.0.0"}, repo_root
    )

    assert field(result, "hit") is False
    reason = field(result, "reason")
    # spec_bundle_hash matches, so the miss is not about the hash or a missing manifest
    assert reason not in (None, "no manifest", "spec_bundle_hash differs")
    assert reason in ("gates differ", "gate_versions differ")
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None