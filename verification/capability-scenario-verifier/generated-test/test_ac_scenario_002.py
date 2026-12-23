# hotdocs-criterion: sha256:b69e9b780fc8c160551060ed4b53c54dc8e65601ad4d537ca0ce2d9be8bc1f2a
import json
from pathlib import Path

import capability_scenario_verifier


KIND_PYTHON_SOURCE = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_keys(report):
    if isinstance(report, dict):
        return set(report.keys())
    return set(vars(report).keys())


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def plant_common(repo_root):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON_SOURCE)
    test_author_src = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle[" + repr("criterion_id") + "]\n"
        "    name = " + repr("test_") + " + cid.lower().replace(" + repr("-") + ", " + repr("_") + ") + " + repr(".py") + "\n"
        "    return {\n"
        "        " + repr("component_id") + ": " + repr("comp-none") + ",\n"
        "        " + repr("criterion_id") + ": cid,\n"
        "        " + repr("model") + ": model,\n"
        "        " + repr("seed") + ": seed,\n"
        "        " + repr("prompt_version") + ": " + repr("v1") + ",\n"
        "        " + repr("cache_hit") + ": False,\n"
        "        " + repr("file") + ": {" + repr("path") + ": " + repr("verification/capabilities/generated-test/") + " + name,\n"
        "                 " + repr("content") + ": " + repr("def test_x():\n    assert True\n") + "},\n"
        "        " + repr("model_call_error") + ": None,\n"
        "        " + repr("repair_attempts") + ": 0,\n"
        "        " + repr("probe_findings") + ": [],\n"
        "    }\n"
    )
    write(repo_root / "gen" / "test-author" / "test_author.py", test_author_src)
    llm_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {" + repr("text") + ": " + repr("pass") + ", "
        + repr("model") + ": model, "
        + repr("backend") + ": " + repr("fake") + ", "
        + repr("model_call_error") + ": None}\n"
    )
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", llm_src)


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
    lines.append("# " + slug.capitalize())
    lines.append("")
    return "\n".join(lines)


def capability_md(cap_id, title):
    suffix = cap_id[len("P-"):]
    fence = "```"
    lines = [
        "---",
        "id: " + cap_id,
        "title: " + title,
        "status: draft",
        "owners: [pipeline-team]",
        "---",
        "",
        "# " + title,
        "",
        "### CS-" + suffix + "-001",
        "",
        "Covers: " + cap_id,
        "Kind: generated-test",
        "",
        fence + "gherkin",
        "Given the capability is set up",
        "When it runs",
        "Then it passes",
        fence,
        "",
    ]
    return "\n".join(lines)


def make_test_author(log_path, content):
    def test_author(bundle):
        cap = bundle["capability_id"]
        sid = bundle["scenario_id"]
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"capability_id": cap, "scenario_id": sid}) + "\n")
        path = (
            "verification/capabilities/" + cap + "/generated-test/test_"
            + sid.lower().replace("-", "_") + ".py"
        )
        return {"model_call_error": None, "file": {"path": path, "content": content}}

    return test_author


def test_report_keys_only_capabilities_realized_in_blast_radius(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)

    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md("foo", realizes=["P-ZERO-EDIT"]))
    write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")
    write(repo_root / "specs" / "components" / "bar" / "component.md",
          component_md("bar"))
    write(repo_root / "gen" / "bar" / "bar.py", "VALUE = 2\n")

    write(repo_root / "specs" / "product" / "zero-edit.md",
          capability_md("P-ZERO-EDIT", "Zero edit"))
    write(repo_root / "specs" / "product" / "unrelated.md",
          capability_md("P-UNRELATED", "Unrelated"))

    log_path = tmp_path / "author.log"
    test_author = make_test_author(log_path, "def test_x():\n    assert True\n")

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"], repo_root, judge=None, test_author=test_author
    )

    assert report_keys(report) == {"P-ZERO-EDIT"}

    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            assert json.loads(line)["capability_id"] != "P-UNRELATED"


def test_sealed_component_code_directory_is_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_common(repo_root)

    write(repo_root / "specs" / "components" / "baz" / "component.md",
          component_md("baz", realizes=["P-SEALED"], sealed=True,
                       source_path="pipeline/baz/"))
    write(repo_root / "pipeline" / "baz" / "baz_sealed_probe_mod.py", "VALUE = 42\n")
    assert not (repo_root / "gen" / "baz").exists()

    write(repo_root / "specs" / "product" / "sealed.md",
          capability_md("P-SEALED", "Sealed"))

    content = (
        "import baz_sealed_probe_mod\n"
        "\n"
        "\n"
        "def test_imports_sealed_code():\n"
        "    assert baz_sealed_probe_mod.VALUE == 42\n"
    )
    log_path = tmp_path / "author.log"
    test_author = make_test_author(log_path, content)

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root, judge=None, test_author=test_author
    )

    assert report_keys(report) == {"P-SEALED"}
    entry = field(report, "P-SEALED")
    scenarios = field(entry, "scenarios")
    assert len(scenarios) == 1
    scenario = scenarios[0]
    assert field(scenario, "id") == "CS-SEALED-001"
    assert field(scenario, "result") == "pass", scenario
    assert field(entry, "overall") == "pass"

    assert log_path.exists()
    calls = [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines()]
    assert any(c["scenario_id"] == "CS-SEALED-001" for c in calls)