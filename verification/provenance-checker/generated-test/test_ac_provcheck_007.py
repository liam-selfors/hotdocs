# hotdocs-criterion: sha256:c65ce168f1d53ee69c3f21c0f2fa9fcef2c5334013e5e6b8c1b391e4793dfee0
"""AC-PROVCHECK-007: check_provenance compares exactly the caller-supplied
spec_bundle_hash against the manifest's own spec_bundle_hash field, and never
computes a spec_bundle_hash of its own (R-PROVCHECK-001)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
OTHER = "sha256:" + "2" * 64
ASSEMBLED = "sha256:" + "3" * 64
PK = "sha256:" + "a" * 64

GATES = {
    "compiler": "cc@1",
    "generated_test": "ta@1",
    "verifier": "vo@1",
    "license_scanner": "ls@1",
    "secret_scanner": "ss@1",
    "generator": "gen@3+v11",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def sha_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_python_adapter(repo_root):
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    src = (
        "KIND = 'python'\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    write(path, src)
    return path


def plant_assembler_stand_in(repo_root, log_path):
    """A spec-bundle-assembler stand-in whose assemble would yield a
    different hash (ASSEMBLED) and logs every call it receives."""
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "ASSEMBLED = " + repr(ASSEMBLED) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "class _Bundle:\n"
        "    def __init__(self, **fields):\n"
        "        self._fields = list(fields)\n"
        "        for k, v in fields.items():\n"
        "            setattr(self, k, v)\n"
        "    def __getitem__(self, key):\n"
        "        if key not in self._fields:\n"
        "            raise KeyError(key)\n"
        "        return getattr(self, key)\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key) if key in self._fields else default\n"
        "    def keys(self):\n"
        "        return list(self._fields)\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    _log('assemble ' + str(component_id) + ' ' + str(mode))\n"
        "    return _Bundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=ASSEMBLED,\n"
        "        spec='',\n"
        "        interface='',\n"
        "        constraints='',\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary='',\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts={'spec': ASSEMBLED, 'dependency_code': ASSEMBLED},\n"
        "    )\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root=None):\n"
        "    _log('assemble_criterion ' + str(component_id) + ' ' + str(criterion_id))\n"
        "    return _Bundle(\n"
        "        component_id=component_id,\n"
        "        criterion_id=criterion_id,\n"
        "        covers='',\n"
        "        criterion_text='',\n"
        "        requirement_text='',\n"
        "        interface='',\n"
        "        glossary='',\n"
        "        dependency_interfaces={},\n"
        "        testing='',\n"
        "        fixtures={},\n"
        "    )\n"
    )
    write(repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py", src)


def plant_component(repo_root):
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
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    write(repo_root / "specs" / "components" / "foo" / "component.md", text)


def manifest(python_entry):
    return {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v11",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": "gen@3+v11",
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
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "assemble.log"

    adapter = plant_python_adapter(repo_root)
    plant_assembler_stand_in(repo_root, log_path)
    plant_component(repo_root)

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": sha_file(adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    data = json.dumps(manifest(python_entry), indent=2, sort_keys=False)
    write(repo_root / "gen" / "foo" / ".provenance.json", data)
    write(repo_root / "verification" / "foo" / ".provenance.json", data)
    return repo_root, log_path


def test_caller_supplied_hash_matching_manifest_is_a_hit(tmp_path):
    repo_root, log_path = build_repo(tmp_path)

    result = provenance_checker.check_provenance(
        "comp-foo", H, dict(GATES), repo_root
    )

    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "verification_report") == {"criteria": []}

    # The checker never computed a hash of its own: the assembler that would
    # have produced a different one was never called.
    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == ""


def test_caller_supplied_hash_differing_from_manifest_is_a_miss(tmp_path):
    repo_root, log_path = build_repo(tmp_path)

    result = provenance_checker.check_provenance(
        "comp-foo", OTHER, dict(GATES), repo_root
    )

    assert field(result, "hit") is False
    assert field(result, "reason") == "spec_bundle_hash differs"
    assert field(result, "verification_report") is None

    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == ""


def test_comparison_uses_only_caller_hash_never_a_recomputed_one(tmp_path):
    repo_root, log_path = build_repo(tmp_path)

    # The value assemble would compute differs from the manifest's; if the
    # checker substituted its own, it could not tell these calls apart.
    miss = provenance_checker.check_provenance(
        "comp-foo", ASSEMBLED, dict(GATES), repo_root
    )
    assert field(miss, "hit") is False
    assert field(miss, "reason") == "spec_bundle_hash differs"

    hit = provenance_checker.check_provenance(
        "comp-foo", H, dict(GATES), repo_root
    )
    assert field(hit, "hit") is True
    assert field(hit, "reason") is None

    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == ""