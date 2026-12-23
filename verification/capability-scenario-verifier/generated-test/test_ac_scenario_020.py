# hotdocs-criterion: sha256:aac8fc5b094a2ff84257e47ef4fd2d22ad4da2166f6df29fa9857011e880b4b2
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ORIGINAL_VERSIONS = {"python": "3.14.6", "packages": {"a": "1.0", "b": "2.0"}}
CHANGED_VERSIONS = {"python": "3.14.7", "packages": {"b": "2.1", "c": "0.1"}}
DIGEST_VERSIONS = {"python": "3.14.6", "packages": "sha256:ab"}

ORIGINAL_CODE = b"VALUE = 1\n"
CHANGED_CODE = b"VALUE = 2\n"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _adapter_source():
    return (
        "import json\n"
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = json.loads((Path(__file__).resolve().parent / "
        + repr("versions.json")
        + ").read_text(encoding="
        + repr("utf-8")
        + "))\n"
        "    return {"
        + repr("ok")
        + ": True, "
        + repr("reason")
        + ": "
        + repr("")
        + ", "
        + repr("versions")
        + ": versions, "
        + repr("lockfile_sha256")
        + ": None, "
        + repr("interpreter")
        + ": sys.executable}\n"
    )


def _test_author_source():
    test_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    test_content = "def test_x():\n    assert True\n"
    return (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    path = " + repr(test_path) + "\n"
        "    content = " + repr(test_content) + "\n"
        "    if repo_root is not None:\n"
        "        target = Path(repo_root) / path\n"
        "        target.parent.mkdir(parents=True, exist_ok=True)\n"
        "        target.write_text(content, encoding=" + repr("utf-8") + ")\n"
        "    return {\n"
        "        " + repr("component_id") + ": bundle.get(" + repr("component_id") + ") if isinstance(bundle, dict) else None,\n"
        "        " + repr("criterion_id") + ": bundle[" + repr("criterion_id") + "],\n"
        "        " + repr("model") + ": model,\n"
        "        " + repr("seed") + ": seed,\n"
        "        " + repr("prompt_version") + ": " + repr("v1") + ",\n"
        "        " + repr("cache_hit") + ": False,\n"
        "        " + repr("file") + ": {" + repr("path") + ": path, " + repr("content") + ": content},\n"
        "        " + repr("model_call_error") + ": None,\n"
        "        " + repr("repair_attempts") + ": 0,\n"
        "        " + repr("probe_findings") + ": [],\n"
        "    }\n"
    )


def _llm_endpoint_source():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {"
        + repr("text") + ": " + repr("pass") + ", "
        + repr("model") + ": model, "
        + repr("backend") + ": " + repr("fake") + ", "
        + repr("model_call_error") + ": None}\n"
    )


def _build_repo(repo_root):
    # planted python adapter, reading versions.json beside it
    adapter_dir = repo_root / "gen" / "kind-python"
    _write(adapter_dir / "kind_python.py", _adapter_source())
    _write(adapter_dir / "versions.json", json.dumps(ORIGINAL_VERSIONS))

    # fake dependencies
    _write(repo_root / "gen" / "test-author" / "test_author.py", _test_author_source())
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source())

    # glossary
    _write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")

    # realizing component
    _write(
        repo_root / "specs" / "components" / "x" / "component.md",
        "---\n"
        "id: comp-x\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A component realizing P-X.\n",
    )
    code = repo_root / "gen" / "x" / "x.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_bytes(ORIGINAL_CODE)

    # capability with one generated-test scenario
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it is used\n"
        "Then it works\n"
        "```\n",
    )


def _set_versions(repo_root, versions):
    _write(repo_root / "gen" / "kind-python" / "versions.json", json.dumps(versions))


def _record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def _set_record_model(repo_root, model):
    path = _record_path(repo_root)
    record = json.loads(path.read_text(encoding="utf-8"))
    record["model"] = model
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")


def test_ac_scenario_020(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    lock = repo_root / "environments" / "python" / "requirements.lock"
    code = repo_root / "gen" / "x" / "x.py"

    # Given the original versions, no lock, and one run
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert _record_path(repo_root).is_file()

    # When versions change
    _set_versions(repo_root, CHANGED_VERSIONS)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.14.6 -> 3.14.7",
    ]

    # When packages become a non-object
    _set_versions(repo_root, DIGEST_VERSIONS)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: packages changed"]

    # Given the original versions again, when a lock is written
    _set_versions(repo_root, ORIGINAL_VERSIONS)
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("x==1\n", encoding="utf-8")
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: lockfile changed"]

    # Given the changed versions and a changed byte of code
    _set_versions(repo_root, CHANGED_VERSIONS)
    code.write_bytes(CHANGED_CODE)
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "reason") == "content differs"
    assert list(field(result, "environment_changes")) == []

    # Undo every change
    _set_versions(repo_root, ORIGINAL_VERSIONS)
    lock.unlink()
    code.write_bytes(ORIGINAL_CODE)

    for bad_model in ("--repo-root=/x", ""):
        _set_record_model(repo_root, bad_model)
        result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
        assert field(result, "hit") is False
        assert field(result, "reason") == "model is not a model id"

    _set_record_model(repo_root, "claude-cli:m")
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None

    # Given no record
    _record_path(repo_root).unlink()
    result = capability_scenario_verifier.check_capability_provenance("P-X", repo_root)
    assert field(result, "reason") == "no record"