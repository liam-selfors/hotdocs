# hotdocs-criterion: sha256:8140bd9f90a0c89b442b6029df1e8ee8180378a20b60763cecbaeac3cdc850f1
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP = "P-X"
SCENARIO = "CS-X-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def adapter_source(versions):
    return (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": " + repr(versions) + ", \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )


def build_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "author.log"

    # The capability.
    write(
        repo / "specs" / "product" / "zero.md",
        "---\n"
        "id: P-X\n"
        "title: Zero\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Zero\n"
        "\n"
        "Some text.\n"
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

    # A realizing component.
    write(
        repo / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(repo / "gen" / "foo" / "foo.py", "VALUE = 1\n")

    # A component that does not realize the capability.
    write(
        repo / "specs" / "components" / "bar" / "component.md",
        "---\n"
        "id: comp-bar\n"
        "title: Bar\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Bar\n",
    )
    write(repo / "gen" / "bar" / "bar.py", "OTHER = 1\n")

    # The planted python adapter.
    write(repo / "gen" / "kind-python" / "kind_python.py", adapter_source({}))

    # Fake test-author.
    write(
        repo / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log)) + ", \"a\") as fh:\n"
        "        fh.write(str(bundle[\"criterion_id\"]) + \"\\n\")\n"
        "    return {\n"
        "        \"component_id\": None,\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\n"
        "            \"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "            \"content\": \"def test_x():\\n    assert True\\n\",\n"
        "        },\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint.
    write(
        repo / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )

    return repo, log


def record_path(repo):
    return repo / "verification" / "capabilities" / CAP / ".provenance.json"


def make_hit(tmp_path):
    repo, log = build_repo(tmp_path)
    capability_scenario_verifier.run_capability_gates(CAP, repo, "m")
    assert record_path(repo).is_file()
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(result, "hit") is True
    return repo, log


def test_code_byte_change_is_content_differs(tmp_path):
    repo, _ = make_hit(tmp_path)
    write(repo / "gen" / "foo" / "foo.py", "VALUE = 2\n")
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "content differs"


def test_capability_spec_change_is_miss(tmp_path):
    repo, _ = make_hit(tmp_path)
    p = repo / "specs" / "product" / "zero.md"
    text = p.read_text()
    assert "Some text." in text
    p.write_text(text.replace("Some text.", "Some test."))
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(result, "hit") is False


def test_python_versions_change_is_environment_differs(tmp_path):
    repo, _ = make_hit(tmp_path)
    write(repo / "gen" / "kind-python" / "kind_python.py", adapter_source({"python": "3.14.7"}))
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(result, "hit") is False
    assert field(result, "reason") == "environment differs"
    assert list(field(result, "environment_changes")) == ["python: python changed"]


def test_unrelated_changes_still_hit(tmp_path):
    repo, _ = make_hit(tmp_path)
    write(repo / "gen" / "bar" / "bar.py", "OTHER = 2\n")
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(result, "hit") is True

    cache = repo / "gen" / "foo" / "__pycache__"
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "foo.cpython-314.pyc").write_bytes(b"\x00\x01junk")
    result = capability_scenario_verifier.check_capability_provenance(CAP, repo)
    assert field(result, "hit") is True


def test_run_gates_after_change_reruns_and_records_new_hash(tmp_path):
    repo, _ = make_hit(tmp_path)
    before = json.loads(record_path(repo).read_text())
    old_hash = before["content_hash"]

    write(repo / "gen" / "foo" / "foo.py", "VALUE = 2\n")
    result = capability_scenario_verifier.run_capability_gates(CAP, repo, "m")

    assert field(result, "hit") is False
    report = field(result, "capability_scenario_report")
    assert report is not None
    entry = report[CAP] if isinstance(report, dict) else getattr(report, CAP)
    scenarios = field(entry, "scenarios")
    ids = [field(s, "id") for s in scenarios]
    assert SCENARIO in ids

    after = json.loads(record_path(repo).read_text())
    assert after["content_hash"] != old_hash
    assert str(after["content_hash"]).startswith("sha256:")