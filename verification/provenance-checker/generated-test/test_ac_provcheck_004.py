# hotdocs-criterion: sha256:32aff763c2411284e77640db630aa2d640d9474d4c6e3de5b52ce464c6dab815
import hashlib
import json
import os
from pathlib import Path

import provenance_checker


H = "sha256:" + "b" * 64
PK = "sha256:" + "a" * 64
ENV_NAME = "VAR_TRUST_JUDGE_PROVENANCE"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_python_adapter(repo_root):
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True, exist_ok=True)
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
        "    return " + repr(guidance_result) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    path = adapter_dir / "kind_python.py"
    path.write_text(source, encoding="utf-8")
    return path


def write_component_md(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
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
    (comp_dir / "component.md").write_text(text, encoding="utf-8")


def build_manifest(criterion_kind, python_entry):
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
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {
            "criteria": [
                {
                    "id": "AC-FOO-001",
                    "covers": "R-FOO-001",
                    "kind": criterion_kind,
                    "result": "pass",
                    "rationale": None,
                }
            ]
        },
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
    }


def write_manifest(repo_root, manifest):
    data = json.dumps(manifest, indent=2, sort_keys=True)
    for rel in ("gen/foo/.provenance.json", "verification/foo/.provenance.json"):
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")


def test_llm_judge_not_trusted_is_a_definitive_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    adapter_path = write_python_adapter(repo_root)
    write_component_md(repo_root)

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_of(adapter_path),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    had_prior = ENV_NAME in os.environ
    prior = os.environ.get(ENV_NAME)
    os.environ[ENV_NAME] = "false"
    try:
        # Scenario: manifest matches H, its report has an llm-judge criterion.
        write_manifest(repo_root, build_manifest("llm-judge", python_entry))
        result = provenance_checker.check_provenance(
            "comp-foo", H, {}, repo_root
        )
        assert field(result, "hit") is False
        assert field(result, "reason") == "llm-judge results not trusted"
        # A definitive miss never carries a partial result (R-PROVCHECK-003).
        assert field(result, "verification_report") is None
        assert field(result, "license_scan") is None
        assert field(result, "secret_scan") is None

        # Control: the same manifest with no llm-judge criterion is a hit,
        # so the miss above comes from the llm-judge exception alone.
        write_manifest(repo_root, build_manifest("generated-test", python_entry))
        control = provenance_checker.check_provenance(
            "comp-foo", H, {}, repo_root
        )
        assert field(control, "hit") is True, field(control, "reason")
    finally:
        if had_prior:
            os.environ[ENV_NAME] = prior
        else:
            os.environ.pop(ENV_NAME, None)