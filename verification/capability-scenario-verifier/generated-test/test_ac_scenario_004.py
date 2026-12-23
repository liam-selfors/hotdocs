# hotdocs-criterion: sha256:901ac7e79230f399ec4773bab5c357e47e0514ffeeeac0e6eb52c808929f9eb6
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAPABILITY_ID = "P-X"
SCENARIO_ID = "CS-X-001"
COMPONENT_ID = "comp-foo"
TEST_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
TEST_CONTENT = "def test_x():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root):
    # Planted python adapter, so no criterion depends on the tool's own.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A realizing, non-sealed component.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "realizes: [" + CAPABILITY_ID + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    _write(
        repo_root / "gen" / "foo" / "foo.py",
        "def foo():\n"
        "    return 1\n",
    )

    # The capability with one generated-test scenario.
    _write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: " + CAPABILITY_ID + "\n"
        "title: X\n"
        "status: draft\n"
        "owners: [team-a]\n"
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
        "Given a foo component\n"
        "When foo is called\n"
        "Then the result is 1\n"
        "```\n",
    )

    # Fake test-author dependency, matching its documented signature and shape.
    author_result_tail = {
        "file": {"path": TEST_PATH, "content": TEST_CONTENT},
        "model_call_error": None,
        "repair_attempts": 0,
        "probe_findings": [],
    }
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    result = {\n"
        "        \"component_id\": " + repr(COMPONENT_ID) + ",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "    }\n"
        "    result.update(" + repr(author_result_tail) + ")\n"
        "    return result\n",
    )

    # Fake llm-endpoint dependency.
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )


def _make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(sorted(str(k) for k in bundle.keys())) + "\n")
        return {
            "model_call_error": None,
            "file": {"path": TEST_PATH, "content": TEST_CONTENT},
        }

    return test_author


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _scenario_entry(report, scenario_id):
    cap = report[CAPABILITY_ID] if isinstance(report, dict) else getattr(report, CAPABILITY_ID)
    for entry in field(cap, "scenarios"):
        if field(entry, "id") == scenario_id:
            return entry
    raise AssertionError("scenario " + repr(scenario_id) + " not in report: " + repr(report))


def test_generated_test_scenario_dispatched_on_every_call(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    log_path = tmp_path / "author_calls.log"
    test_author = _make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root, judge=None, test_author=test_author
    )
    assert len(_read_log(log_path)) == 1

    capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root, judge=None, test_author=test_author
    )
    assert len(_read_log(log_path)) == 2


def test_bundle_keys_are_exactly_the_scenario_shape(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)
    log_path = tmp_path / "author_calls.log"

    capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root, judge=None, test_author=_make_test_author(log_path)
    )

    calls = _read_log(log_path)
    assert len(calls) == 1
    assert set(calls[0]) == {"capability_id", "scenario_id", "covers", "kind", "gherkin", "file"}
    assert len(calls[0]) == 6


def test_generated_test_scenario_without_test_author_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_repo(repo_root)

    report = capability_scenario_verifier.run_capability_scenarios(
        [COMPONENT_ID], repo_root
    )

    entry = _scenario_entry(report, SCENARIO_ID)
    assert field(entry, "result") == "fail"