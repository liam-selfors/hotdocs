# hotdocs-criterion: sha256:c5e6f9c93d3af6aa83bb684ac185c7c833d1e20e73e1610f6f874a085c43d3f5
import json
import sys
from pathlib import Path

import capability_scenario_verifier


CAP_ID = "P-X"
SCENARIO_ID = "CS-X-001"
GENERATED_PATH = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
GENERATED_CONTENT = "def test_x():\n    assert True\n"
EXPECTED_BUNDLE_KEYS = {"capability_id", "scenario_id", "covers", "kind", "gherkin", "file"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_entry(report, key):
    try:
        return report[key]
    except (TypeError, KeyError):
        pass
    if hasattr(report, "to_dict"):
        return report.to_dict()[key]
    return getattr(report, key)


def scenario_result(report, scenario_id):
    entry = report_entry(report, CAP_ID)
    for sc in field(entry, "scenarios"):
        if field(sc, "id") == scenario_id:
            return field(sc, "result")
    raise AssertionError("scenario " + scenario_id + " not in report")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    # Planted python adapter (test spec).
    _write(
        repo / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    # A component realizing P-X, unsealed, with code under gen/foo/.
    _write(
        repo / "specs" / "components" / "foo" / "component.md",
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
    _write(repo / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # The capability with one generated-test scenario.
    _write(
        repo / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# P-X\n"
        "\n"
        "### CS-X-001\n"
        "\n"
        "Covers: P-X\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a foo component\n"
        "When it runs\n"
        "Then it works\n"
        "```\n",
    )

    # Fake test-author module (documented signature and full result shape).
    _write(
        repo / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {\n"
        "        \"component_id\": \"comp-foo\",\n"
        "        \"criterion_id\": bundle[\"criterion_id\"],\n"
        "        \"model\": model,\n"
        "        \"seed\": seed,\n"
        "        \"prompt_version\": \"v1\",\n"
        "        \"cache_hit\": False,\n"
        "        \"file\": {\"path\": " + repr(GENERATED_PATH) + ", \"content\": " + repr(GENERATED_CONTENT) + "},\n"
        "        \"model_call_error\": None,\n"
        "        \"repair_attempts\": 0,\n"
        "        \"probe_findings\": [],\n"
        "    }\n",
    )

    # Fake llm-endpoint module (documented signature and full response shape).
    _write(
        repo / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"PASS\", \"model\": model, \"backend\": \"fake\", \"model_call_error\": None}\n",
    )
    return repo


def make_test_author(log_path):
    def test_author(bundle):
        keys = sorted(bundle.keys()) if isinstance(bundle, dict) else sorted(vars(bundle).keys())
        with open(log_path, "a") as fh:
            fh.write(json.dumps({"keys": keys}) + "\n")
        return {
            "model_call_error": None,
            "file": {"path": GENERATED_PATH, "content": GENERATED_CONTENT},
        }

    return test_author


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def test_generated_test_scenario_dispatched_on_every_call(tmp_path):
    repo = build_repo(tmp_path)
    log_path = tmp_path / "author_calls.log"
    author = make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo, judge=None, test_author=author
    )
    first_count = len(read_log(log_path))
    assert first_count >= 1, "test_author was not invoked on the first call"

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo, judge=None, test_author=author
    )
    second_count = len(read_log(log_path))
    assert second_count > first_count, "second call short-circuited the test_author dispatch"


def test_bundle_keys_are_exactly_the_scenario_shape(tmp_path):
    repo = build_repo(tmp_path)
    log_path = tmp_path / "author_calls.log"
    author = make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo, judge=None, test_author=author
    )
    calls = read_log(log_path)
    assert calls, "test_author was never invoked"
    for call in calls:
        assert set(call["keys"]) == EXPECTED_BUNDLE_KEYS


def test_generated_test_scenario_fails_without_test_author(tmp_path):
    repo = build_repo(tmp_path)

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo
    )
    assert scenario_result(report, SCENARIO_ID) == "fail"