# hotdocs-criterion: sha256:a6aac7215563c5a30a01ad8e9b26fa022d7a58ead098a8f539ae499e8bc98c65
import os
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"
COMPONENT_ID = "comp-foo"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except Exception:
        pass
    to_dict = getattr(report, "to_dict", None)
    if callable(to_dict):
        return to_dict()[capability_id]
    raise AssertionError("cannot read capability " + repr(capability_id) + " from report " + repr(report))


def scenario_entry(report, capability_id, scenario_id):
    cap = capability_entry(report, capability_id)
    for entry in field(cap, "scenarios"):
        if field(entry, "id") == scenario_id:
            return entry
    raise AssertionError("no scenario " + repr(scenario_id) + " in " + repr(cap))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "author_test.log"

    # Planted python adapter.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing component.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def foo():\n"
        "    return 1\n",
    )

    # The capability with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "### " + SCENARIO_ID + "\n"
        "\n"
        "Covers: " + CAPABILITY_ID + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # Fake test-author module, matching author_test's documented signature.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = \"generated_test@3.0.0\"\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", \"a\", encoding=\"utf-8\") as fh:\n"
        "        fh.write(str(bundle.get(\"criterion_id\")) + \"\\n\")\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\"),\n"
        "        \"criterion_id\": bundle.get(\"criterion_id\"),\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(TEST_PATH) + ", \"content\": " + repr(TEST_CONTENT) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint module.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    return repo_root


def make_recording_author(calls):
    def test_author(bundle):
        calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": TEST_CONTENT},
        }

    return test_author


def test_generated_test_scenario_dispatched_on_every_call(tmp_path):
    repo_root = make_repo(tmp_path)
    calls = []
    author = make_recording_author(calls)

    capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root, test_author=author
    )
    assert len(calls) == 1

    capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root, test_author=author
    )
    assert len(calls) == 2


def test_bundle_has_exactly_the_scenario_keys(tmp_path):
    repo_root = make_repo(tmp_path)
    calls = []
    author = make_recording_author(calls)

    capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root, test_author=author
    )

    assert len(calls) == 1
    bundle = calls[0]
    assert isinstance(bundle, dict)
    assert set(bundle.keys()) == {
        "capability_id",
        "scenario_id",
        "covers",
        "kind",
        "gherkin",
        "file",
    }


def test_generated_test_scenario_fails_without_test_author(tmp_path):
    repo_root = make_repo(tmp_path)

    report = capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root
    )

    entry = scenario_entry(report, CAPABILITY_ID, SCENARIO_ID)
    assert field(entry, "result") == "fail"