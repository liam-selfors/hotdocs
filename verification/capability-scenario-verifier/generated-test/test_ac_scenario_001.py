# hotdocs-criterion: sha256:6b05684814b9cad0641505209133974478028640dc83928d0ab338cb39126fa5
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_mapping(value):
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "keys") and hasattr(value, "__getitem__"):
        return {k: value[k] for k in value.keys()}
    return vars(value)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_component(repo_root, slug):
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Component " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Component " + slug + "\n"
        "\n"
        "A fixture component realizing P-X.\n",
    )
    write(
        repo_root / "gen" / slug / (slug + ".py"),
        "def value():\n    return 1\n",
    )


def build_capability(repo_root):
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "A fixture product capability.\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a system assembled from alpha and beta\n"
        "When the capability is exercised\n"
        "Then it works\n"
        "```\n",
    )


def plant_dependencies(repo_root):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"P-X\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/test_cs_x_001.py\",\n"
        "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )


def test_ac_scenario_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_component(repo_root, "alpha")
    build_component(repo_root, "beta")
    build_capability(repo_root)
    plant_dependencies(repo_root)

    marker = tmp_path / "scenario_ran.log"
    call_log = tmp_path / "test_author_calls.log"

    test_content = (
        "def test_x():\n"
        "    with open(" + repr(str(marker)) + ", \"a\") as fh:\n"
        "        fh.write(\"ran\\n\")\n"
        "    assert True\n"
    )

    def fake_test_author(bundle):
        if isinstance(bundle, dict):
            scenario_id = bundle.get("scenario_id")
        else:
            scenario_id = getattr(bundle, "scenario_id", None)
        with open(call_log, "a") as fh:
            fh.write(json.dumps({"scenario_id": scenario_id}) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": test_content,
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha", "comp-beta"], repo_root, judge=None, test_author=fake_test_author
    )
    mapping = as_mapping(report)

    # The test_author was dispatched exactly once, for the one scenario.
    assert call_log.is_file()
    calls = [json.loads(line) for line in call_log.read_text().splitlines() if line.strip()]
    assert len(calls) == 1
    assert calls[0]["scenario_id"] in (None, "CS-X-001")

    # The scenario's test was actually run.
    assert marker.is_file(), "the authored scenario test was never run"
    assert "ran" in marker.read_text()

    # Keyed by the capability's P-id, never by either component.
    keys = set(mapping.keys())
    assert keys == {"P-X"}
    for forbidden in ("comp-alpha", "comp-beta", "alpha", "beta"):
        assert forbidden not in keys

    entry = mapping["P-X"]
    assert field(entry, "overall") == "pass"
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass"