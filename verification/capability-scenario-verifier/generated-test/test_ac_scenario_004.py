# hotdocs-criterion: sha256:60311bb10c010c6f7d709034c139ac966fbb42612701ef860fb7aacc0c7d56b8
import sys
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"
EXPECTED_BUNDLE_KEYS = {"capability_id", "scenario_id", "covers", "kind", "gherkin", "file"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    if hasattr(report, "to_dict"):
        return report.to_dict()[capability_id]
    try:
        return report[capability_id]
    except TypeError:
        return getattr(report, capability_id)


def scenario_result(report, capability_id, scenario_id):
    entry = capability_entry(report, capability_id)
    for scenario in field(entry, "scenarios"):
        if field(scenario, "id") == scenario_id:
            return field(scenario, "result")
    raise AssertionError("scenario " + scenario_id + " not in report: " + repr(report))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root):
    repo_root = Path(repo_root)

    # Planted python asset adapter, per the component's test spec.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A component realizing the capability.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n"
        "    return 1\n",
    )

    # The capability with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "### " + SCENARIO_ID + "\n"
        "\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo component\n"
        "When the value is read\n"
        "Then the value is one\n"
        "```\n",
    )

    # Fake test-author module, matching the real documented signature and shape.
    result_literal = (
        "{\"component_id\": None, \"criterion_id\": bundle[\"criterion_id\"], "
        "\"model\": model, \"seed\": seed, \"prompt_version\": \"v1\", \"cache_hit\": False, "
        "\"file\": {\"path\": "
        + repr("verification/capabilities/P-X/generated-test/test_cs_x_001.py")
        + ", \"content\": "
        + repr("def test_x():\n    assert True\n")
        + "}, \"model_call_error\": None, \"repair_attempts\": 0, \"probe_findings\": []}"
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return " + result_literal + "\n",
    )

    # Fake llm-endpoint module.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )
    return repo_root


def make_recording_test_author(calls):
    def test_author(bundle):
        calls.append(dict(bundle) if isinstance(bundle, dict) else bundle)
        scenario_id = bundle["scenario_id"] if isinstance(bundle, dict) else getattr(bundle, "scenario_id")
        name = "test_" + str(scenario_id).lower().replace("-", "_") + ".py"
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/" + CAPABILITY_ID + "/generated-test/" + name,
                "content": "def test_x():\n    assert True\n",
            },
        }

    return test_author


def test_generated_test_dispatched_on_every_call(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    calls = []
    author = make_recording_test_author(calls)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=author
    )
    assert len(calls) == 1, "first call did not dispatch to test_author"

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=author
    )
    assert len(calls) == 2, "second call short-circuited dispatch to test_author"


def test_bundle_keys_are_exactly_the_scenario_shape(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    calls = []
    author = make_recording_test_author(calls)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=author
    )

    assert len(calls) == 1
    bundle = calls[0]
    assert isinstance(bundle, dict), "bundle is not a dict: " + repr(type(bundle))
    assert set(bundle.keys()) == EXPECTED_BUNDLE_KEYS
    assert bundle["scenario_id"] == SCENARIO_ID
    assert bundle["capability_id"] == CAPABILITY_ID


def test_generated_test_without_test_author_fails(tmp_path):
    repo_root = build_repo(tmp_path / "repo")

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root
    )

    assert scenario_result(report, CAPABILITY_ID, SCENARIO_ID) == "fail"