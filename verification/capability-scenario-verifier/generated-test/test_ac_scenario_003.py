# hotdocs-criterion: sha256:65c0c110ff8863b757b6f6f4c8f42ae1dc518897c12788b4eccbee2031412084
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
    except (TypeError, KeyError):
        return getattr(report, pid)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_common(repo_root, log_path):
    # The python kind adapter, planted so nothing depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    # Fake test-author module, with the documented signature and full result shape.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('module_author_test\\n')\n"
        "    cid = bundle['criterion_id']\n"
        "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': '',\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/P-X/generated-test/' + name,\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    # Fake llm-endpoint module, with the documented signature and full response shape.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('module_complete\\n')\n"
        "    return {'text': '{\"result\": \"pass\", \"rationale\": \"ok\"}',\n"
        "            'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def plant_component(repo_root, pid):
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team]\n"
        "realizes: [" + pid + "]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n    return 1\n",
    )


def plant_capability(repo_root, pid, scenarios):
    text = (
        "---\n"
        "id: " + pid + "\n"
        "title: Capability " + pid + "\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# " + pid + "\n"
        "\n"
        "A capability.\n"
    )
    for sid, kind in scenarios:
        text += (
            "\n"
            "### " + sid + "\n"
            "\n"
            "Covers: " + pid + "\n"
            "Kind: " + kind + "\n"
            "\n"
            "```gherkin\n"
            "Given the system is set up\n"
            "When the user does a thing\n"
            "Then the thing is done\n"
            "```\n"
        )
    write(repo_root / "specs" / "product" / (pid.lower() + ".md"), text)


def make_test_author(log_path):
    def test_author(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("injected_test_author\n")
        sid = bundle["scenario_id"]
        name = "test_" + sid.lower().replace("-", "_") + ".py"
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/" + name,
                "content": "def test_x():\n    assert True\n",
            },
        }
    return test_author


def make_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("injected_judge\n")
        return {"result": "fail", "rationale": "because"}
    return judge


def test_mixed_scenarios_report_per_scenario_entries(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    plant_common(repo_root, log_path)
    plant_component(repo_root, "P-X")
    plant_capability(
        repo_root,
        "P-X",
        [("CS-X-001", "generated-test"), ("CS-X-002", "llm-judge")],
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"],
        repo_root,
        judge=make_judge(log_path),
        test_author=make_test_author(log_path),
    )

    entry = capability_entry(report, "P-X")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 2

    by_kind = {field(s, "kind"): s for s in scenarios}
    assert set(by_kind) == {"generated-test", "llm-judge"}

    gen_entry = by_kind["generated-test"]
    judge_entry = by_kind["llm-judge"]
    assert field(gen_entry, "id") == "CS-X-001"
    assert field(judge_entry, "id") == "CS-X-002"
    assert not has_field(gen_entry, "rationale")
    assert field(judge_entry, "rationale") == "because"
    assert field(entry, "overall") == "fail"


def test_capability_without_scenarios_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    plant_common(repo_root, log_path)
    plant_component(repo_root, "P-Y")
    plant_capability(repo_root, "P-Y", [])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"],
        repo_root,
        judge=make_judge(log_path),
        test_author=make_test_author(log_path),
    )

    entry = capability_entry(report, "P-Y")
    assert field(entry, "overall") == "fail"
    assert list(field(entry, "scenarios")) == []


def test_llm_judge_only_without_judge_is_skipped(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    plant_common(repo_root, log_path)
    plant_component(repo_root, "P-Z")
    plant_capability(repo_root, "P-Z", [("CS-Z-001", "llm-judge")])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"],
        repo_root,
    )

    entry = capability_entry(report, "P-Z")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    assert field(scenarios[0], "id") == "CS-Z-001"
    assert field(scenarios[0], "kind") == "llm-judge"
    assert field(scenarios[0], "result") == "skipped"
    assert field(entry, "overall") == "skipped"