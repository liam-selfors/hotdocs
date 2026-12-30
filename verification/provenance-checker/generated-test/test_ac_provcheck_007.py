# hotdocs-criterion: sha256:03992f0f38db869fa951c7715c4d9cc9a7be1791c213eecc9116ccc974c4f511
"""AC-PROVCHECK-007: check_provenance compares exactly the caller-supplied
spec_bundle_hash against the manifest's own spec_bundle_hash field and never
computes a spec_bundle_hash of its own (R-PROVCHECK-001)."""

import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


H = "sha256:" + "a" * 64
H_OTHER = "sha256:" + "b" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha256_of(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verification_report():
    return {
        "component_id": "comp-foo",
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


def license_scan():
    return {
        "component_id": "comp-foo",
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


def secret_scan():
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


PYTHON_ADAPTER_SOURCE = (
    "KIND = 'python'\n"
    "\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\n"
    "        'ok': True,\n"
    "        'reason': '',\n"
    "        'versions': {'python': '3.12.4', 'packages': 'sha256:' + 'a' * 64},\n"
    "        'lockfile_sha256': None,\n"
    "        'interpreter': '/fake/python',\n"
    "    }\n"
)


def assembler_source(log_path, bundle_hash):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "BUNDLE_HASH = " + repr(bundle_hash) + "\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class _Bundle:\n"
        "    def __init__(self, **kw):\n"
        "        self._kw = kw\n"
        "        for k, v in kw.items():\n"
        "            setattr(self, k, v)\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return self._kw[key]\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return self._kw.get(key, default)\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'mode': mode}) + '\\n')\n"
        "    return _Bundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=BUNDLE_HASH,\n"
        "        spec='',\n"
        "        interface='',\n"
        "        constraints='',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "        indirect_code={},\n"
        "        testing_hash='sha256:e',\n"
        "    )\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise PreconditionFailure('not used')\n"
        "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    return {}\n"
    )


@pytest.fixture
def repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    side = tmp_path / "side"
    side.mkdir()

    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER_SOURCE)

    comp = repo_root / "specs" / "components" / "foo" / "component.md"
    comp.parent.mkdir(parents=True)
    comp.write_text(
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

    # A stand-in spec-bundle-assembler whose own hash differs from the
    # manifest's: if check_provenance computed a hash itself, it would get
    # this one rather than the caller's.
    log_path = side / "assemble.log"
    asm = repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py"
    asm.parent.mkdir(parents=True)
    asm.write_text(assembler_source(log_path, H_OTHER))

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha256_of(adapter),
        "versions": {"python": "3.12.4", "packages": "sha256:" + "a" * 64},
        "lockfile_sha256": None,
    }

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
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report(),
        "license_scan": license_scan(),
        "secret_scan": secret_scan(),
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    data = json.dumps(manifest, indent=2).encode("utf-8")
    for rel in ("gen/foo/.provenance.json", "verification/foo/.provenance.json"):
        p = repo_root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    return repo_root


def test_matching_caller_hash_hits_even_though_assembler_reports_another(repo):
    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is True, field(result, "reason")
    assert field(result, "reason") is None
    assert field(result, "verification_report") == verification_report()
    assert field(result, "license_scan") == license_scan()
    assert field(result, "secret_scan") == secret_scan()


def test_other_caller_hash_misses_even_though_assembler_reports_it(repo):
    result = provenance_checker.check_provenance("comp-foo", H_OTHER, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_cli_uses_the_supplied_hash(repo, capsys):
    code = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash=" + H,
        "--gate-versions={}",
        "--repo-root=" + str(repo),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert doc["hit"] is True
    assert doc["reason"] is None

    code = provenance_checker.main([
        "check", "comp-foo",
        "--spec-bundle-hash", H_OTHER,
        "--gate-versions", "{}",
        "--repo-root", str(repo),
        "--format", "json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert doc["hit"] is False
    assert doc["reason"] == "spec_bundle_hash differs"