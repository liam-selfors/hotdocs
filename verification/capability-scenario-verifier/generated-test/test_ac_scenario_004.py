# hotdocs-criterion: sha256:ae3ebfa7b499ed6fc5de4da24fd2e23f03e2a8aae9e026938f65809e1b831272
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"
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
        return getattr(report, capability_id)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(repo_root):
    # Planted python adapter, so no scenario depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing, unsealed component.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def run():\n"
        "    return 1\n",
    )

    # The capability, with one generated-test scenario.
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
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
        "Given a foo\n"
        "When it runs\n"
        "Then it passes\n"
        "```\n",
    )

    # Small fake test-author and llm-endpoint modules, never called with
    # injected callables but supplied as the fixtures document says.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = " + repr("generated_test@3.0.0") + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": None,\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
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
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def make_test_author(log_path):
    def test_author(bundle):
        keys = sorted(bundle.keys()) if isinstance(bundle, dict) else sorted(vars(bundle).keys())
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(keys) + "\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": TEST_CONTENT},
        }

    return test_author


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def scenario_result(report, scenario_id):
    entry = capability_entry(report, CAPABILITY_ID)
    for scenario in field(entry, "scenarios"):
        if field(scenario, "id") == scenario_id:
            return field(scenario, "result")
    raise AssertionError("scenario " + scenario_id + " not in report")


def test_generated_test_scenario_dispatched_on_every_call(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    log_path = tmp_path / "test_author.log"
    author = make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=author
    )
    assert len(read_log(log_path)) == 1

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=author
    )
    assert len(read_log(log_path)) == 2


def test_bundle_keys_are_exactly_the_scenario_shape(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)
    log_path = tmp_path / "test_author.log"

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, test_author=make_test_author(log_path)
    )

    calls = read_log(log_path)
    assert len(calls) == 1
    assert set(calls[0]) == {"capability_id", "scenario_id", "covers", "kind", "gherkin", "file"}
    assert len(calls[0]) == 6


def test_generated_test_scenario_without_test_author_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root
    )

    assert scenario_result(report, SCENARIO_ID) == "fail"