# hotdocs-criterion: sha256:5aec2a92f1707c414435efe58c84a11a452c7afa94ec14a4533873514cbd7aab
"""AC-SCENARIO-003: per-scenario report entries, rationale only on llm-judge,
and the overall aggregation rules (fail when no scenarios, skipped when all
skipped, fail when any failed)."""

import sys
from pathlib import Path

import capability_scenario_verifier


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name) and getattr(value, name) is not None


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


FAKE_AUTHOR_SOURCE = (
    "import os\n"
    "\n"
    "\n"
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    log = os.environ.get('CSV_FAKE_LOG')\n"
    "    if log:\n"
    "        with open(log, 'a') as fh:\n"
    "            fh.write('author_test\\n')\n"
    "    cid = bundle['criterion_id']\n"
    "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
    "    return {\n"
    "        'component_id': '',\n"
    "        'criterion_id': cid,\n"
    "        'model': model,\n"
    "        'seed': seed,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'file': {'path': 'verification/capabilities/fake/generated-test/' + name,\n"
    "                 'content': 'def test_x():\\n    assert True\\n'},\n"
    "        'model_call_error': None,\n"
    "        'repair_attempts': 0,\n"
    "        'probe_findings': [],\n"
    "    }\n"
)

FAKE_ENDPOINT_SOURCE = (
    "import os\n"
    "\n"
    "\n"
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    log = os.environ.get('CSV_FAKE_LOG')\n"
    "    if log:\n"
    "        with open(log, 'a') as fh:\n"
    "            fh.write('complete\\n')\n"
    "    return {\n"
    "        'text': " + repr('{"result": "pass", "rationale": "fake"}') + ",\n"
    "        'model': model,\n"
    "        'backend': 'fake',\n"
    "        'model_call_error': None,\n"
    "    }\n"
)

KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def scenario_section(scenario_id, capability_id, kind):
    return (
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + capability_id + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given the system is assembled\n"
        "When the user runs it\n"
        "Then it behaves as described\n"
        "```\n"
        "\n"
    )


def build_repo(tmp_path, monkeypatch, capability_id, sections):
    """Build a synthetic repo_root holding one non-sealed component that
    realizes `capability_id`, and one capability file with `sections`
    (list of (scenario_id, kind))."""
    repo = tmp_path / "repo"
    repo.mkdir()
    log = tmp_path / "fake_calls.log"
    monkeypatch.setenv("CSV_FAKE_LOG", str(log))

    slug = "alpha-thing"
    write(
        repo / "specs" / "components" / slug / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Alpha Thing\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [" + capability_id + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Alpha Thing\n"
        "\n"
        "A fixture component.\n",
    )
    write(repo / "gen" / slug / "alpha_thing.py", "def value():\n    return 1\n")

    body = (
        "---\n"
        "id: " + capability_id + "\n"
        "title: Fixture Capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# " + capability_id + "\n"
        "\n"
        "A fixture capability.\n"
        "\n"
    )
    for scenario_id, kind in sections:
        body += scenario_section(scenario_id, capability_id, kind)
    write(repo / "specs" / "product" / "fixture-capability.md", body)

    write(repo / "gen" / "test-author" / "test_author.py", FAKE_AUTHOR_SOURCE)
    write(repo / "gen" / "llm-endpoint" / "llm_endpoint.py", FAKE_ENDPOINT_SOURCE)
    write(repo / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)
    return repo, log


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except (TypeError, KeyError):
        return getattr(report, capability_id)


def by_id(scenarios):
    return {field(s, "id"): s for s in scenarios}


# ---------------------------------------------------------------------------
# tests
# ---------------------------------------------------------------------------

def test_mixed_scenarios_report_rationale_only_on_llm_judge_and_overall_fail(tmp_path, monkeypatch):
    cap = "P-ALPHA"
    repo, _log = build_repo(
        tmp_path, monkeypatch, cap,
        [("CS-ALPHA-001", "generated-test"), ("CS-ALPHA-002", "llm-judge")],
    )
    calls_log = tmp_path / "injected_calls.log"

    def fake_test_author(bundle):
        with open(calls_log, "a") as fh:
            fh.write("test_author\n")
        sid = bundle["scenario_id"] if isinstance(bundle, dict) else getattr(bundle, "scenario_id")
        name = "test_" + sid.lower().replace("-", "_") + ".py"
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/" + cap + "/generated-test/" + name,
                "content": "def test_x():\n    assert True\n",
            },
        }

    def fake_judge(bundle):
        with open(calls_log, "a") as fh:
            fh.write("judge\n")
        return {"result": "fail", "rationale": "because"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha-thing"], repo, judge=fake_judge, test_author=fake_test_author,
    )

    entry = capability_entry(report, cap)
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 2

    indexed = by_id(scenarios)
    assert set(indexed) == {"CS-ALPHA-001", "CS-ALPHA-002"}

    gen_entry = indexed["CS-ALPHA-001"]
    judge_entry = indexed["CS-ALPHA-002"]

    assert field(gen_entry, "kind") == "generated-test"
    assert field(gen_entry, "result") == "pass"
    assert not has_field(gen_entry, "rationale")

    assert field(judge_entry, "kind") == "llm-judge"
    assert field(judge_entry, "result") == "fail"
    assert field(judge_entry, "rationale") == "because"

    assert field(entry, "overall") == "fail"

    calls = calls_log.read_text().splitlines()
    assert "test_author" in calls
    assert "judge" in calls


def test_capability_without_scenarios_fails_with_empty_list(tmp_path, monkeypatch):
    cap = "P-BETA"
    repo, _log = build_repo(tmp_path, monkeypatch, cap, [])

    def fake_test_author(bundle):
        raise AssertionError("test_author must not be called")

    def fake_judge(bundle):
        raise AssertionError("judge must not be called")

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha-thing"], repo, judge=fake_judge, test_author=fake_test_author,
    )

    entry = capability_entry(report, cap)
    assert list(field(entry, "scenarios")) == []
    assert field(entry, "overall") == "fail"


def test_only_llm_judge_without_judge_is_skipped(tmp_path, monkeypatch):
    cap = "P-GAMMA"
    repo, _log = build_repo(
        tmp_path, monkeypatch, cap, [("CS-GAMMA-001", "llm-judge")],
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha-thing"], repo,
    )

    entry = capability_entry(report, cap)
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    only = scenarios[0]
    assert field(only, "id") == "CS-GAMMA-001"
    assert field(only, "kind") == "llm-judge"
    assert field(only, "result") == "skipped"
    assert field(entry, "overall") == "skipped"