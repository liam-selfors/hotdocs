# hotdocs-criterion: sha256:aa79727ee0baad17923b1fda1b6fa5e253ecf925f9f8f62b3d3da6f1ebd47881
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def entry_for(report, key):
    if isinstance(report, dict):
        return report[key]
    try:
        return report[key]
    except (TypeError, KeyError):
        return getattr(report, key)


KIND_PYTHON_SRC = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

FAKE_TEST_AUTHOR_SRC = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    return {\n"
    "        \"component_id\": \"\",\n"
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
    "    }\n"
)

FAKE_LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
    "            \"model_call_error\": None}\n"
)

COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "realizes: [P-X]\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "A fixture component.\n"
)

REQUIREMENT_MD = (
    "# R-FOO-001\n"
    "\n"
    "**R-FOO-001** — The component MUST return one.\n"
)

ACCEPTANCE_MD = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: llm-judge\n"
    "\n"
    "```gherkin\n"
    "Given the component\n"
    "When it is called\n"
    "Then it returns one\n"
    "```\n"
)

PRODUCT_MD = (
    "---\n"
    "id: P-X\n"
    "title: Capability X\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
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
    "Given a foo component\n"
    "When it is used\n"
    "Then it works\n"
    "```\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def build_repo(repo_root):
    repo_root = Path(repo_root)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SRC)
    write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR_SRC)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT_SRC)
    write(repo_root / "specs" / "components" / "foo" / "component.md", COMPONENT_MD)
    write(repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md", REQUIREMENT_MD)
    write(repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md", ACCEPTANCE_MD)
    write(repo_root / "gen" / "foo" / "foo.py", "def one():\n    return 1\n")
    write(repo_root / "specs" / "product" / "x.md", PRODUCT_MD)
    return repo_root


def make_test_author(log_path):
    def test_author(bundle):
        keys = sorted(bundle.keys()) if isinstance(bundle, dict) else sorted(vars(bundle).keys())
        with open(log_path, "a") as fh:
            fh.write(json.dumps(keys) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }
    return test_author


def read_log(log_path):
    if not Path(log_path).exists():
        return []
    return [json.loads(line) for line in Path(log_path).read_text().splitlines() if line.strip()]


def scenario_entry(report, scenario_id):
    cap = entry_for(report, "P-X")
    for s in field(cap, "scenarios"):
        if field(s, "id") == scenario_id:
            return s
    raise AssertionError("scenario " + repr(scenario_id) + " not in report")


def test_second_run_still_dispatches_to_test_author(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    log_path = tmp_path / "author.log"
    author = make_test_author(log_path)

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )
    assert len(read_log(log_path)) == 1

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=author
    )
    assert len(read_log(log_path)) == 2


def test_bundle_keys_are_exactly_the_scenario_shape(tmp_path):
    repo_root = build_repo(tmp_path / "repo")
    log_path = tmp_path / "author.log"

    capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=make_test_author(log_path)
    )
    calls = read_log(log_path)
    assert len(calls) == 1
    assert set(calls[0]) == {"capability_id", "scenario_id", "covers", "kind", "gherkin", "file"}


def test_generated_test_without_test_author_fails(tmp_path):
    repo_root = build_repo(tmp_path / "repo")

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=None
    )
    entry = scenario_entry(report, "CS-X-001")
    assert field(entry, "kind") == "generated-test"
    assert field(entry, "result") == "fail"