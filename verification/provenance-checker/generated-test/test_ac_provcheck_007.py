# hotdocs-criterion: sha256:24670d181ab116790fa8bf428d03138eb2dfa9127bae73ee2974ab51569212b7
import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


H = "sha256:" + "1" * 64
H_OTHER = "sha256:" + "2" * 64
PK = "sha256:" + "a" * 64


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _kind_python_source():
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr("") + ", "
        + repr("test_author") + ": " + repr("") + "}\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {" + repr("ok") + ": True, "
        + repr("reason") + ": " + repr("") + ", "
        + repr("versions") + ": {" + repr("python") + ": " + repr("3.12.4") + ", "
        + repr("packages") + ": " + repr(PK) + "}, "
        + repr("lockfile_sha256") + ": None, "
        + repr("interpreter") + ": " + repr("/fake/python") + "}\n"
    )


def _assembler_source(log_path, returned_hash):
    return (
        "class _Bundle:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "    def __getitem__(self, key):\n"
        "        return self.__dict__[key]\n"
        "    def get(self, key, default=None):\n"
        "        return self.__dict__.get(key, default)\n"
        "\n"
        "def assemble(component_id, repo_root, mode=" + repr("cold") + "):\n"
        "    with open(" + repr(str(log_path)) + ", " + repr("a") + ") as f:\n"
        "        f.write(" + repr("assemble ") + " + str(component_id) + " + repr("\n") + ")\n"
        "    return _Bundle(\n"
        "        component_id=component_id,\n"
        "        spec_bundle_hash=" + repr(returned_hash) + ",\n"
        "        spec=" + repr("") + ",\n"
        "        interface=" + repr("") + ",\n"
        "        constraints=" + repr("") + ",\n"
        "        dependency_interfaces={},\n"
        "        dependency_context={},\n"
        "        dependency_usage={},\n"
        "        vars={},\n"
        "        glossary=" + repr("") + ",\n"
        "        hint_code=None,\n"
        "        spec_bundle_parts={},\n"
        "    )\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
    )


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "assemble.log"
    log_path.write_text("", encoding="utf-8")

    kind_python = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(kind_python, _kind_python_source())
    pa = "sha256:" + hashlib.sha256(kind_python.read_bytes()).hexdigest()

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
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest))
    return repo_root, log_path, manifest


def test_comparison_uses_exactly_the_caller_supplied_hash(tmp_path):
    repo_root, log_path, manifest = _build_repo(tmp_path)
    assembler = repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py"

    # A stand-in assembler that would compute a hash DIFFERENT from the
    # manifest's: the caller-supplied H must still produce a hit.
    _write(assembler, _assembler_source(log_path, H_OTHER))
    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    assert field(result, "hit") is True, field(result, "reason")
    assert field(result, "reason") is None
    assert field(result, "verification_report") == manifest["verification_report"]

    # A stand-in assembler that would compute a hash MATCHING the manifest's:
    # a different caller-supplied hash must still produce a miss.
    _write(assembler, _assembler_source(log_path, H))
    result = provenance_checker.check_provenance("comp-foo", H_OTHER, {}, repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") in (
        "spec_bundle_hash differs",
        "hash formula differs",
        "dependency code differs",
    )
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None

    # check_provenance never computes a spec_bundle_hash of its own.
    assert log_path.read_text(encoding="utf-8") == ""

    # The manifest itself was only read, never rewritten.
    on_disk = json.loads((repo_root / "gen" / "foo" / ".provenance.json").read_text(encoding="utf-8"))
    assert on_disk["spec_bundle_hash"] == H