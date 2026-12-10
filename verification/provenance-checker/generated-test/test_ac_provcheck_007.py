# hotdocs-criterion: sha256:6db7f4519cca4d2bdbccecda37bc59b94d23826d8cf45132bef3fb5c51e66add
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
OTHER = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


PYTHON_ADAPTER_SRC = (
    "KIND = 'python'\n"
    "\n"
    "def guidance():\n"
    "    return {'generator': '', 'test_author': ''}\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {'ok': True, 'reason': '', 'versions': {'python': '3.12.4', 'packages': "
    + repr(PK)
    + "}, 'lockfile_sha256': None, 'interpreter': '/fake/python'}\n"
)


def _assembler_src(log_path, returned_hash):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def assemble(component_id, repo_root=None, mode='cold'):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, str(repo_root), mode]) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': " + repr(returned_hash) + ",\n"
        "        'spec': '',\n"
        "        'interface': '',\n"
        "        'constraints': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'dependency_context': {},\n"
        "        'dependency_usage': {},\n"
        "        'vars': {},\n"
        "        'glossary': '',\n"
        "        'hint_code': None,\n"
        "        'spec_bundle_parts': {'spec': 'sha256:" + "3" * 64 + "', 'dependency_code': 'sha256:" + "4" * 64 + "'},\n"
        "    }\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    raise RuntimeError('not used')\n"
    )


def _build_repo(tmp_path, assembler_hash):
    repo = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_path = logs / "assemble.log"

    comp_dir = repo / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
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

    kind_dir = repo / "gen" / "kind-python"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_python.py").write_text(PYTHON_ADAPTER_SRC)
    pa = _sha(kind_dir / "kind_python.py")

    asm_dir = repo / "gen" / "spec-bundle-assembler"
    asm_dir.mkdir(parents=True, exist_ok=True)
    (asm_dir / "spec_bundle_assembler.py").write_text(_assembler_src(log_path, assembler_hash))

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest = {
        "spec_bundle_hash": H,
        "gate_versions": {},
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [p_entry],
        "drivers": [],
    }
    gen_foo = repo / "gen" / "foo"
    gen_foo.mkdir(parents=True, exist_ok=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest))
    return repo, log_path


def _assemble_calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text().splitlines() if line.strip()]


def test_caller_supplied_hash_matching_manifest_hits_even_if_bundle_would_differ(tmp_path):
    # The assembler would report a different hash; the checker must not consult it.
    repo, log_path = _build_repo(tmp_path, assembler_hash=OTHER)

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo)

    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert _assemble_calls(log_path) == []


def test_caller_supplied_hash_differing_from_manifest_misses_even_if_bundle_matches(tmp_path):
    # The assembler would report the manifest's own hash; the checker must still
    # compare against the caller-supplied one and miss.
    repo, log_path = _build_repo(tmp_path, assembler_hash=H)

    result = provenance_checker.check_provenance("comp-foo", OTHER, {}, repo)

    assert field(result, "hit") is False
    assert field(result, "reason") in ("spec_bundle_hash differs", "hash formula differs")
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None
    assert _assemble_calls(log_path) == []