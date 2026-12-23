# hotdocs-criterion: sha256:c550414170c592a30860db361a274b1c8cf563d2407e021cbf6b8c794637a9be
import hashlib
import json
import os
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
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
        "def guidance():\n"
        "    return dict(" + repr(guidance_result) + ")\n"
        "\n"
        "def provision(repo_root):\n"
        "    import copy\n"
        "    return copy.deepcopy(" + repr(provision_result) + ")\n"
    )
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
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


def _manifest(python_entry):
    return {
        "spec_bundle_hash": H,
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
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {
            "criteria": [
                {
                    "id": "AC-FOO-001",
                    "covers": "R-FOO-001",
                    "kind": "llm-judge",
                    "result": "pass",
                    "rationale": "looks right",
                }
            ]
        },
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }


def test_llm_judge_not_trusted_when_var_false_is_a_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    pa = _plant_python_adapter(repo_root)
    _plant_component(repo_root)

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest_text = json.dumps(_manifest(python_entry), indent=2)
    _write(repo_root / "gen" / "foo" / ".provenance.json", manifest_text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", manifest_text)

    os.environ["VAR_TRUST_JUDGE_PROVENANCE"] = "false"
    try:
        result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    finally:
        os.environ.pop("VAR_TRUST_JUDGE_PROVENANCE", None)

    assert field(result, "hit") is False