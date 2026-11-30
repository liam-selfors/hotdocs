# hotdocs-criterion: sha256:2381d7fe89d95ab30a423a5356514fe79f931866105cb535495290881f924aaa
import json
import os
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_keys(report):
    if isinstance(report, dict) or hasattr(report, "keys"):
        return set(report.keys())
    return set(vars(report))


def report_entry(report, key):
    if isinstance(report, dict) or hasattr(report, "__getitem__"):
        return report[key]
    return getattr(report, key)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def plant_python_adapter(repo_root):
    src = (
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n"
    )
    write(repo_root / "gen" / "kind-python" / "kind_python.py", src)


def plant_fake_test_author_module(repo_root):
    src = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[\"criterion_id\"]\n"
        "    _text = bundle[\"criterion_text\"]\n"
        "    name = \"test_\" + cid.lower().replace(\"-\", \"_\") + \".py\"\n"
        "    return {\n"
        "        \"component_id\": bundle.get(\"component_id\"),\n"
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
    write(repo_root / "gen" / "test-author" / "test_author.py", src)


def plant_fake_llm_endpoint_module(repo_root):
    src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {\"text\": \"pass\", \"model\": model, \"backend\": \"fake\",\n"
        "            \"model_call_error\": None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", src)


def plant_component(repo_root, slug):
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# " + slug.capitalize() + "\n"
        "\n"
        "A fixture component.\n"
    )
    write(repo_root / "specs" / "components" / slug / "component.md", text)
    write(
        repo_root / "gen" / slug / (slug + ".py"),
        "def hello():\n    return " + repr(slug) + "\n",
    )


def plant_capability(repo_root):
    text = (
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
        "Given the system is assembled\n"
        "When the user does X\n"
        "Then X happens\n"
        "```\n"
    )
    write(repo_root / "specs" / "product" / "x.md", text)


def test_ac_scenario_001(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_python_adapter(repo_root)
    plant_fake_test_author_module(repo_root)
    plant_fake_llm_endpoint_module(repo_root)
    plant_component(repo_root, "alpha")
    plant_component(repo_root, "beta")
    plant_capability(repo_root)

    author_log = tmp_path / "author_calls.log"
    ran_marker = tmp_path / "scenario_test_ran.txt"
    rel_path = "verification/capabilities/P-X/generated-test/test_cs_x_001.py"
    content = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    Path(" + repr(str(ran_marker)) + ").write_text('ran')\n"
        "    assert True\n"
    )

    def fake_test_author(bundle):
        sid = bundle["scenario_id"] if isinstance(bundle, dict) else getattr(bundle, "scenario_id")
        with open(author_log, "a") as fh:
            fh.write(str(sid) + "\n")
        target = repo_root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        return {"model_call_error": None, "file": {"path": rel_path, "content": content}}

    def fake_judge(bundle):
        return {"result": "pass", "rationale": "fake judge"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-alpha", "comp-beta"],
        repo_root,
        judge=fake_judge,
        test_author=fake_test_author,
    )

    # test_author was dispatched exactly once, for the one scenario
    assert author_log.is_file()
    calls = [line for line in author_log.read_text().splitlines() if line.strip()]
    assert calls == ["CS-X-001"]

    # the scenario's test was actually run
    assert ran_marker.is_file(), "the generated scenario test was never run"
    assert ran_marker.read_text() == "ran"

    # keyed by the capability's P-id, never by either component
    keys = report_keys(report)
    assert keys == {"P-X"}
    for bad in ("comp-alpha", "comp-beta", "alpha", "beta"):
        assert bad not in keys

    entry = report_entry(report, "P-X")
    assert field(entry, "overall") == "pass"
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    sc = scenarios[0]
    assert field(sc, "id") == "CS-X-001"
    assert field(sc, "kind") == "generated-test"
    assert field(sc, "result") == "pass"