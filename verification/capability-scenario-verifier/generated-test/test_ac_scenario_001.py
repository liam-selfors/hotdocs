# hotdocs-criterion: sha256:65062bad32eba16584c0aeee486fdd2e42683e24f01e690eb6c606429d12d9a4
import json
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_mapping(report):
    if isinstance(report, dict):
        return report
    if hasattr(report, "keys") and hasattr(report, "__getitem__"):
        return {k: report[k] for k in report.keys()}
    if hasattr(report, "to_dict"):
        return report.to_dict()
    return dict(vars(report))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(slug):
    return (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Component " + slug + "\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Component " + slug + "\n"
        "\n"
        "A fixture component.\n"
    )


CAPABILITY_MD = (
    "---\n"
    "id: P-X\n"
    "title: Capability X\n"
    "status: draft\n"
    "owners: [test-team]\n"
    "---\n"
    "\n"
    "# Capability X\n"
    "\n"
    "A fixture capability.\n"
    "\n"
    "### CS-X-001\n"
    "\n"
    "Covers: P-X\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given a fixture system\n"
    "When the scenario runs\n"
    "Then it passes\n"
    "```\n"
)

KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

FAKE_TEST_AUTHOR = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    cid = bundle[\"criterion_id\"]\n"
    "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
    "    return {\n"
    "        \"component_id\": None,\n"
    "        \"criterion_id\": cid,\n"
    "        \"model\": model,\n"
    "        \"seed\": seed,\n"
    "        \"prompt_version\": \"v1\",\n"
    "        \"cache_hit\": False,\n"
    "        \"file\": {\"path\": \"verification/capabilities/P-X/generated-test/\" + name,\n"
    "                 \"content\": \"def test_x():\\n    assert True\\n\"},\n"
    "        \"model_call_error\": None,\n"
    "        \"repair_attempts\": 0,\n"
    "        \"probe_findings\": [],\n"
    "    }\n"
)

FAKE_LLM_ENDPOINT = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
    "            \"model_call_error\": None}\n"
)


def build_repo(repo_root):
    for slug in ("alpha", "beta"):
        write(repo_root / "specs" / "components" / slug / "component.md", component_md(slug))
        write(repo_root / "gen" / slug / (slug + ".py"),
              "def value():\n    return " + repr(slug) + "\n")
    write(repo_root / "specs" / "product" / "x.md", CAPABILITY_MD)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)
    write(repo_root / "gen" / "test-author" / "test_author.py", FAKE_TEST_AUTHOR)
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_LLM_ENDPOINT)


def test_ac_scenario_001_report_keyed_by_capability(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    call_log = tmp_path / "author_calls.log"
    ran_marker = tmp_path / "scenario_test_ran.txt"

    test_content = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    Path(" + repr(str(ran_marker)) + ").write_text(\"ran\")\n"
        "    assert True\n"
    )

    def fake_test_author(bundle):
        if isinstance(bundle, dict):
            sid = bundle.get("scenario_id")
        else:
            sid = getattr(bundle, "scenario_id", None)
        with open(call_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"scenario_id": sid}) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": test_content,
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha", "comp-beta"], repo_root, test_author=fake_test_author
    )

    # The injected test_author was dispatched exactly once, for the one scenario.
    assert call_log.is_file()
    lines = [l for l in call_log.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1
    assert json.loads(lines[0])["scenario_id"] == "CS-X-001"

    # The scenario's test was actually run.
    assert ran_marker.is_file()
    assert ran_marker.read_text() == "ran"

    # Keyed by the capability's P-id, never by either component.
    mapping = as_mapping(report)
    keys = set(mapping.keys())
    assert keys == {"P-X"}
    for comp in ("comp-alpha", "comp-beta", "alpha", "beta"):
        assert comp not in keys

    entry = mapping["P-X"]
    assert field(entry, "overall") == "pass"
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-X-001"
    assert field(scenario, "kind") == "generated-test"
    assert field(scenario, "result") == "pass"