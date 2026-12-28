# hotdocs-criterion: sha256:5b4dfe59417b9d9db0be3d6eef2dd96a3d24d6e2cf14f9f31d621057527314d7
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_keys(report):
    if isinstance(report, dict):
        return set(report.keys())
    if hasattr(report, "keys"):
        return set(report.keys())
    if hasattr(report, "to_dict"):
        return set(report.to_dict().keys())
    return set(vars(report).keys())


def report_entry(report, key):
    if isinstance(report, dict) or hasattr(report, "__getitem__"):
        return report[key]
    if hasattr(report, "to_dict"):
        return report.to_dict()[key]
    return getattr(report, key)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_common(repo_root, log_path):
    write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "def author_test(bundle, model, seed=0, repo_root=None, llm_backend=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('module_author_test ' + str(bundle['criterion_id']) + '\\n')\n"
        "    sid = str(bundle['criterion_id'])\n"
        "    cap = 'P-' + sid[len('CS-'):].rsplit('-', 1)[0]\n"
        "    name = 'test_' + sid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': None,\n"
        "        'criterion_id': sid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/capabilities/' + cap + '/generated-test/' + name,\n"
        "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, backend=None, **params):\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def component_md(slug, realizes=None, sealed=False, source_path=None):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + slug.capitalize(),
        "status: draft",
        "owners: [pipeline-team]",
    ]
    if realizes is not None:
        lines.append("realizes: [" + ", ".join(realizes) + "]")
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: " + source_path)
    else:
        lines.append("sealed: false")
    lines.append("---")
    lines.append("")
    lines.append("# comp-" + slug)
    lines.append("")
    lines.append("A fixture component.")
    lines.append("")
    return "\n".join(lines)


def capability_md(cap_id, suffix):
    sid = "CS-" + suffix + "-001"
    return "\n".join([
        "---",
        "id: " + cap_id,
        "title: " + cap_id,
        "status: draft",
        "owners: [pipeline-team]",
        "---",
        "",
        "# " + cap_id,
        "",
        "### " + sid,
        "",
        "Covers: " + cap_id,
        "Kind: generated-test",
        "",
        "```gherkin",
        "Given a fixture",
        "When it runs",
        "Then it works",
        "```",
        "",
    ])


def make_test_author(log_path, content):
    def test_author(bundle):
        sid = str(bundle["scenario_id"])
        cap = str(bundle["capability_id"])
        with open(log_path, "a") as fh:
            fh.write("injected_test_author " + sid + "\n")
        name = "test_" + sid.lower().replace("-", "_") + ".py"
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/" + cap + "/generated-test/" + name,
                "content": content,
            },
        }
    return test_author


def judge(bundle):
    return {"result": "pass", "rationale": "fixture judge"}


def test_only_intersecting_capability_is_reported(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    plant_common(repo_root, log_path)

    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md("foo", realizes=["P-ZERO-EDIT"]))
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")
    write(repo_root / "specs" / "components" / "bar" / "component.md",
          component_md("bar"))
    write(repo_root / "gen" / "bar" / "bar.py", "VALUE = 2\n")

    write(repo_root / "specs" / "product" / "zero-edit.md",
          capability_md("P-ZERO-EDIT", "ZERO-EDIT"))
    write(repo_root / "specs" / "product" / "unrelated.md",
          capability_md("P-UNRELATED", "UNRELATED"))

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"],
        repo_root,
        judge=judge,
        test_author=make_test_author(log_path, "def test_x():\n    assert True\n"),
    )

    assert report_keys(report) == {"P-ZERO-EDIT"}


def test_sealed_component_code_directory_is_its_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    plant_common(repo_root, log_path)

    write(repo_root / "specs" / "components" / "baz" / "component.md",
          component_md("baz", realizes=["P-SEALED"], sealed=True,
                       source_path="pipeline/baz/"))
    write(repo_root / "pipeline" / "baz" / "baz_sealed_core.py",
          "VALUE = 42\n")
    assert not (repo_root / "gen" / "baz").exists()

    write(repo_root / "specs" / "product" / "sealed.md",
          capability_md("P-SEALED", "SEALED"))

    content = (
        "import baz_sealed_core\n"
        "\n"
        "\n"
        "def test_imports_sealed_code():\n"
        "    assert baz_sealed_core.VALUE == 42\n"
    )

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"],
        repo_root,
        judge=judge,
        test_author=make_test_author(log_path, content),
    )

    assert report_keys(report) == {"P-SEALED"}
    entry = report_entry(report, "P-SEALED")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-SEALED-001"
    detail = scenario if isinstance(scenario, dict) else vars(scenario)
    assert field(scenario, "result") == "pass", json.dumps(detail, default=str)
    assert field(entry, "overall") == "pass"
    assert log_path.is_file()
    assert "CS-SEALED-001" in log_path.read_text()