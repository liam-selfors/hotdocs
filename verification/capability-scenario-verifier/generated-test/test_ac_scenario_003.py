# hotdocs-criterion: sha256:19da269359a75a8b0d7c8b5a1946fecac87100323b2b044f375f127959a0554a
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return getattr(value, name, None) is not None


def capability_entry(report, capability_id):
    if isinstance(report, dict):
        return report[capability_id]
    try:
        return report[capability_id]
    except TypeError:
        return getattr(report, capability_id)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_common(repo_root):
    # The planted python adapter, so no criterion depends on the tool's own.
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )

    log_path = repo_root / "fake_calls.log"

    # Fake test-author module (flat shape), matching author_test's signature.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    slug = str(bundle['criterion_id']).lower().replace('-', '_')\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id'),\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {\n"
        "            'path': 'verification/capabilities/P-X/generated-test/test_' + slug + '.py',\n"
        "            'content': 'def test_x():\\n    assert True\\n',\n"
        "        },\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )

    # Fake llm-endpoint module (flat shape), matching complete's signature.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    return {'text': '{\"result\": \"pass\", \"rationale\": \"ok\"}', 'model': model,\n"
        "            'backend': 'fake', 'model_call_error': None}\n",
    )

    # A component realizing P-X, with its code under gen/foo/.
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
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")


def scenario_section(scenario_id, kind):
    return (
        "### " + scenario_id + "\n"
        "\n"
        "Covers: P-X\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        "Given the system is assembled\n"
        "When the user runs it\n"
        "Then it works\n"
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
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# X\n"
        "\n"
        "A capability.\n"
        "\n" + "".join(sections),
    )


def test_mixed_scenarios_generated_test_pass_llm_judge_fail(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(
        repo_root,
        [
            scenario_section("CS-X-001", "generated-test"),
            scenario_section("CS-X-002", "llm-judge"),
        ],
    )

    author_calls = []
    judge_calls = []

    def fake_test_author(bundle):
        author_calls.append(bundle)
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    def fake_judge(bundle):
        judge_calls.append(bundle)
        return {"result": "fail", "rationale": "because"}

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=fake_judge, test_author=fake_test_author
    )

    cap = capability_entry(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 2

    by_kind = {field(s, "kind"): s for s in scenarios}
    assert set(by_kind) == {"generated-test", "llm-judge"}

    gt = by_kind["generated-test"]
    assert field(gt, "id") == "CS-X-001"
    assert field(gt, "result") == "pass"
    assert not has_field(gt, "rationale")

    lj = by_kind["llm-judge"]
    assert field(lj, "id") == "CS-X-002"
    assert field(lj, "result") == "fail"
    assert field(lj, "rationale") == "because"

    assert field(cap, "overall") == "fail"
    assert len(author_calls) == 1
    assert len(judge_calls) == 1


def test_capability_with_no_scenarios_fails_with_empty_list(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(repo_root, [])

    report = capability_scenario_verifier.run_capability_scenarios(["comp-foo"], repo_root)

    cap = capability_entry(report, "P-X")
    assert field(cap, "overall") == "fail"
    assert list(field(cap, "scenarios")) == []


def test_only_llm_judge_without_judge_is_skipped(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)
    write_capability(repo_root, [scenario_section("CS-X-001", "llm-judge")])

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo"], repo_root, judge=None, test_author=None
    )

    cap = capability_entry(report, "P-X")
    scenarios = list(field(cap, "scenarios"))
    assert len(scenarios) == 1
    entry = scenarios[0]
    assert field(entry, "id") == "CS-X-001"
    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    assert field(cap, "overall") == "skipped"