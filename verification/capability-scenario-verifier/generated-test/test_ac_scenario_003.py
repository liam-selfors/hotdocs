# hotdocs-criterion: sha256:63c159e276d59b60d1cebfbe414c450a312590bfbbd71738746bb5a8b75c638c
import os
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name) and getattr(value, name) is not None


def capability_entry(report, pid):
    if isinstance(report, dict):
        return report[pid]
    try:
        return report[pid]
    except Exception:
        return getattr(report, pid)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def build_repo(root, scenarios):
    """scenarios: list of (scenario_id, kind) tuples."""
    # The planted python adapter.
    write(root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)

    # Fake test-author module, matching the documented signature and shape.
    write(
        root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": \"\",\n"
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
        "    }\n",
    )

    # Fake llm-endpoint module.
    write(
        root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"ok\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n",
    )

    # A component realizing P-X.
    write(
        root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    # The capability.
    text = (
        "---\n"
        "id: P-X\n"
        "title: Capability X\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Capability X\n"
        "\n"
        "Some description of the capability.\n"
    )
    for sid, kind in scenarios:
        text += (
            "\n"
            "### " + sid + "\n"
            "\n"
            "Covers: P-X\n"
            "Kind: " + kind + "\n"
            "\n"
            "```gherkin\n"
            "Given a running system\n"
            "When the user does a thing\n"
            "Then the thing is done\n"
            "```\n"
        )
    write(root / "specs" / "product" / "x.md", text)


def fake_test_author(bundle):
    return {
        "model_call_error": None,
        "file": {
            "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
            "content": "def test_x():\n    assert True\n",
        },
    }


def fake_judge_fail(bundle):
    return {"result": "fail", "rationale": "because"}


def test_mixed_scenarios_generated_test_and_failing_judge(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(
        repo_root,
        [("CS-X-001", "generated-test"), ("CS-X-002", "llm-judge")],
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=fake_judge_fail, test_author=fake_test_author
    )

    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 2

    by_kind = {field(s, "kind"): s for s in scenarios}
    assert set(by_kind) == {"generated-test", "llm-judge"}

    gen_entry = by_kind["generated-test"]
    assert field(gen_entry, "id") == "CS-X-001"
    assert not has_field(gen_entry, "rationale")

    judge_entry = by_kind["llm-judge"]
    assert field(judge_entry, "id") == "CS-X-002"
    assert field(judge_entry, "rationale") == "because"
    assert field(judge_entry, "result") == "fail"

    assert field(entry, "overall") == "fail"


def test_capability_with_no_scenarios_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root, [])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=fake_judge_fail, test_author=fake_test_author
    )

    entry = capability_entry(report, "P-X")
    assert field(entry, "overall") == "fail"
    assert list(field(entry, "scenarios")) == []


def test_only_llm_judge_without_judge_is_skipped(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root, [("CS-X-001", "llm-judge")])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=fake_test_author
    )

    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == "CS-X-001"
    assert field(scenarios[0], "kind") == "llm-judge"
    assert field(scenarios[0], "result") == "skipped"
    assert field(entry, "overall") == "skipped"