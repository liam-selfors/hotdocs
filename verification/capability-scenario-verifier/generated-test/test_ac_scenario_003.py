# hotdocs-criterion: sha256:1048fedbdfd38b4fa5d2057fbfac16ab74709f65ff6112ac4ddd698de3eab26b
import sys
from collections.abc import Mapping
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    if isinstance(value, Mapping):
        return value[name]
    return getattr(value, name)


def has_field(value, name):
    if isinstance(value, Mapping):
        return name in value
    return getattr(value, name, None) is not None


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_common(repo_root):
    # The planted python adapter, so nothing depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    log = repo_root.parent / (repo_root.name + "-fake-calls.log")
    # Fake test-author, matching the documented signature and result shape.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test\\n')\n"
        "    cid = bundle['criterion_id']\n"
        "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': None,\n"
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
    # Fake llm-endpoint, matching the documented signature and response shape.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': '{\"result\": \"pass\", \"rationale\": \"ok\"}',\n"
        "            'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )
    # A realizing component, unsealed, with its code under gen/foo/.
    write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [a]\n"
        "realizes: [P-X]\n"
        "sealed: false\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(
        repo_root / "gen" / "foo" / "foo.py",
        "def value():\n"
        "    return 1\n",
    )


def scenario_section(sid, kind):
    return (
        "### " + sid + "\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given the system is assembled\n"
        "When the user acts\n"
        "Then the outcome holds\n"
        "```\n"
        "\n"
    )


def write_capability(repo_root, sections):
    write(
        repo_root / "specs" / "product" / "x.md",
        "---\n"
        "id: P-X\n"
        "title: X\n"
        "status: draft\n"
        "owners: [a]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "The X capability.\n"
        "\n"
        + "".join(sections),
    )


def entry_by_id(scenarios, sid):
    matches = [s for s in scenarios if field(s, "id") == sid]
    assert len(matches) == 1, scenarios
    return matches[0]


def test_generated_test_and_llm_judge_scenarios(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(
        repo_root,
        [scenario_section("CS-X-001", "generated-test"),
         scenario_section("CS-X-002", "llm-judge")],
    )

    calls = []

    def test_author(bundle):
        calls.append("test_author")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    def judge(bundle):
        calls.append("judge")
        return {"result": "fail", "rationale": "because"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=judge, test_author=test_author
    )

    cap = field(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 2, scenarios

    gen_entry = entry_by_id(scenarios, "CS-X-001")
    assert field(gen_entry, "kind") == "generated-test"
    assert not has_field(gen_entry, "rationale"), gen_entry

    judge_entry = entry_by_id(scenarios, "CS-X-002")
    assert field(judge_entry, "kind") == "llm-judge"
    assert field(judge_entry, "rationale") == "because"
    assert field(judge_entry, "result") == "fail"

    assert field(cap, "overall") == "fail"
    assert "judge" in calls


def test_capability_without_scenarios_fails(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(repo_root, [])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root
    )

    cap = field(report, "P-X")
    assert field(cap, "overall") == "fail"
    assert list(field(cap, "scenarios")) == []


def test_only_llm_judge_without_judge_is_skipped(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(repo_root, [scenario_section("CS-X-001", "llm-judge")])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root
    )

    cap = field(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 1, scenarios
    entry = entry_by_id(scenarios, "CS-X-001")
    assert field(entry, "result") == "skipped"
    assert field(cap, "overall") == "skipped"