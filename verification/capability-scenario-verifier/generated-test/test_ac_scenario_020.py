# hotdocs-criterion: sha256:0f91388801d201e187febdb020919a4466b7c42216224e202b08da709e9a02a2
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ORIGINAL_VERSIONS = {"python": "3.14.6", "packages": {"a": "1.0", "b": "2.0"}}
CHANGED_VERSIONS = {"python": "3.14.7", "packages": {"b": "2.1", "c": "0.1"}}
HASHED_VERSIONS = {"python": "3.14.6", "packages": "sha256:ab"}

ORIGINAL_CODE = "VALUE = 1\n"
CHANGED_CODE = "VALUE = 2\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def set_versions(repo_root, versions):
    write(repo_root / "gen" / "kind-python" / "versions.json", json.dumps(versions))


def build_repo(repo_root):
    # Planted python adapter: its versions come from versions.json beside it.
    adapter_src = (
        "import json\n"
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    versions = json.loads((Path(__file__).parent / "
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
        + ": None,\n"
        "            "
        + repr("interpreter")
        + ": sys.executable}\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", adapter_src)
    set_versions(repo_root, ORIGINAL_VERSIONS)

    # Fake test-author returning a passing test.
    author_src = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        "
        + repr("component_id")
        + ": "
        + repr("comp-foo")
        + ",\n"
        "        "
        + repr("criterion_id")
        + ": bundle["
        + repr("criterion_id")
        + "],\n"
        "        "
        + repr("model")
        + ": model,\n"
        "        "
        + repr("seed")
        + ": seed,\n"
        "        "
        + repr("prompt_version")
        + ": "
        + repr("v1")
        + ",\n"
        "        "
        + repr("cache_hit")
        + ": False,\n"
        "        "
        + repr("file")
        + ": {"
        + repr("path")
        + ": "
        + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py")
        + ", "
        + repr("content")
        + ": "
        + repr("def test_x():\n    assert True\n")
        + "},\n"
        "        "
        + repr("model_call_error")
        + ": None,\n"
        "        "
        + repr("repair_attempts")
        + ": 0,\n"
        "        "
        + repr("probe_findings")
        + ": [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    # Fake llm-endpoint.
    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {"
        + repr("text")
        + ": "
        + repr("ok")
        + ", "
        + repr("model")
        + ": model, "
        + repr("backend")
        + ": "
        + repr("fake")
        + ", "
        + repr("model_call_error")
        + ": None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    # Realizing component.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo_root / "gen" / "foo" / "foo.py", ORIGINAL_CODE)

    # Capability with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a thing\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )


def record_path(repo_root):
    return repo_root / "verification" / "capabilities" / "P-X" / ".provenance.json"


def lock_path(repo_root):
    return repo_root / "environments" / "python" / "requirements.lock"


def check(repo_root):
    return capability_scenario_verifier.check_capability_provenance("P-X", repo_root)


def set_model(repo_root, model):
    path = record_path(repo_root)
    record = json.loads(path.read_text(encoding="utf-8"))
    record["model"] = model
    path.write_text(json.dumps(record, indent=2), encoding="utf-8")


def test_ac_scenario_020(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    assert not lock_path(repo_root).exists()
    capability_scenario_verifier.run_capability_gates("P-X", repo_root, "m")
    assert record_path(repo_root).is_file()

    # Versions change.
    set_versions(repo_root, CHANGED_VERSIONS)
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == [
        "python: a removed (1.0)",
        "python: b 2.0 -> 2.1",
        "python: c added (0.1)",
        "python: python 3.14.6 -> 3.14.7",
    ]

    # Packages become a string.
    set_versions(repo_root, HASHED_VERSIONS)
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: packages changed"]

    # Original versions, but a lock appears.
    set_versions(repo_root, ORIGINAL_VERSIONS)
    write(lock_path(repo_root), "x==1\n")
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: lockfile changed"]
    lock_path(repo_root).unlink()

    # Changed versions and changed code: content differs comes first.
    set_versions(repo_root, CHANGED_VERSIONS)
    write(repo_root / "gen" / "foo" / "foo.py", CHANGED_CODE)
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "capability_scenario_report") is None
    assert field(result, "reason") == "content differs"
    assert list(field(result, "environment_changes")) == []

    # Undo everything.
    set_versions(repo_root, ORIGINAL_VERSIONS)
    write(repo_root / "gen" / "foo" / "foo.py", ORIGINAL_CODE)
    assert not lock_path(repo_root).exists()

    for bad_model in ("--repo-root=/x", ""):
        set_model(repo_root, bad_model)
        result = check(repo_root)
        assert field(result, "hit") is False, bad_model
        assert field(result, "capability_scenario_report") is None, bad_model
        assert field(result, "reason") == "model is not a model id", bad_model

    set_model(repo_root, "claude-cli:m")
    result = check(repo_root)
    assert field(result, "hit") is True
    assert field(result, "reason") is None
    assert field(result, "capability_scenario_report") is not None

    # No record.
    record_path(repo_root).unlink()
    result = check(repo_root)
    assert field(result, "hit") is False
    assert field(result, "reason") == "no record"