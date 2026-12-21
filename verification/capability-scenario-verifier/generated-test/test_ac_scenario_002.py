# hotdocs-criterion: sha256:9e2a83202c1aa5e66aac09265f203991a38ecc1ec9c58ad7c3d5ddc6f0dea237
"""AC-SCENARIO-002: the capability-intersection lookup reads `realizes`
from each component.md, and a sealed component's code directory is its
`source_path`."""

import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def report_keys(report):
    if hasattr(report, "keys"):
        return sorted(report.keys())
    return sorted(k for k in vars(report) if not k.startswith("_"))


def report_entry(report, key):
    if hasattr(report, "keys"):
        return report[key]
    return getattr(report, key)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


KIND_PYTHON = (
    "import sys\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
    "            \"interpreter\": sys.executable}\n"
)

SEALED_TEST_CONTENT = (
    "import baz\n"
    "\n"
    "\n"
    "def test_sealed_code_importable():\n"
    "    assert baz.SEALED_VALUE == 42\n"
)

TRIVIAL_TEST_CONTENT = "def test_x():\n    assert True\n"


def scenario_test_path(capability_id, scenario_id):
    return (
        "verification/capabilities/"
        + capability_id
        + "/generated-test/test_"
        + scenario_id.lower().replace("-", "_")
        + ".py"
    )


def content_for(scenario_id):
    if "SEALED" in scenario_id:
        return SEALED_TEST_CONTENT
    return TRIVIAL_TEST_CONTENT


def fake_test_author_source():
    return (
        "def _content(cid):\n"
        "    if 'SEALED' in cid:\n"
        "        return " + repr(SEALED_TEST_CONTENT) + "\n"
        "    return " + repr(TRIVIAL_TEST_CONTENT) + "\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle['criterion_id']\n"
        "    cap = 'P-' + cid[3:].rsplit('-', 1)[0]\n"
        "    path = 'verification/capabilities/' + cap + '/generated-test/test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id', cap),\n"
        "        'criterion_id': cid,\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': path, 'content': _content(cid)},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def fake_llm_endpoint_source():
    return (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'VERDICT: pass', 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )


def component_md(slug, realizes=None, sealed=False, source_path=None):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + slug.capitalize() + " fixture",
        "status: draft",
        "owners: [pipeline-team]",
    ]
    if realizes is not None:
        lines.append("realizes: [" + ", ".join(realizes) + "]")
    lines.append("sealed: " + ("true" if sealed else "false"))
    if source_path is not None:
        lines.append("source_path: " + source_path)
    lines += ["---", "", "# comp-" + slug, "", "A fixture component.", ""]
    return "\n".join(lines)


def capability_md(capability_id, title):
    short = capability_id[2:]
    sid = "CS-" + short + "-001"
    lines = [
        "---",
        "id: " + capability_id,
        "title: " + title,
        "status: draft",
        "owners: [pipeline-team]",
        "---",
        "",
        "# " + capability_id,
        "",
        "### " + sid,
        "",
        "Covers: " + capability_id,
        "Kind: generated-test",
        "",
        "```gherkin",
        "Given a fixture",
        "When it runs",
        "Then it works",
        "```",
        "",
    ]
    return "\n".join(lines)


def base_repo(repo_root):
    write(repo_root / "gen" / "kind-python" / "kind_python.py", KIND_PYTHON)
    write(repo_root / "gen" / "test-author" / "test_author.py", fake_test_author_source())
    write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", fake_llm_endpoint_source())
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Fixture** - a test fixture.\n")


def injected_test_author(bundle):
    sid = bundle.get("scenario_id") or bundle.get("criterion_id")
    cap = bundle.get("capability_id") or ("P-" + sid[3:].rsplit("-", 1)[0])
    return {
        "model_call_error": None,
        "file": {"path": scenario_test_path(cap, sid), "content": content_for(sid)},
    }


def test_report_holds_only_capabilities_realized_in_blast_radius(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    base_repo(repo_root)

    write(repo_root / "specs" / "components" / "foo" / "component.md",
          component_md("foo", realizes=["P-ZERO-EDIT"], sealed=False))
    write(repo_root / "gen" / "foo" / "foo.py", "def foo():\n    return 1\n")

    write(repo_root / "specs" / "components" / "bar" / "component.md",
          component_md("bar", realizes=None, sealed=False))
    write(repo_root / "gen" / "bar" / "bar.py", "def bar():\n    return 2\n")

    write(repo_root / "specs" / "product" / "zero-edit.md",
          capability_md("P-ZERO-EDIT", "Zero edit"))
    write(repo_root / "specs" / "product" / "unrelated.md",
          capability_md("P-UNRELATED", "Unrelated"))

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"], repo_root, judge=None, test_author=injected_test_author
    )

    assert report_keys(report) == ["P-ZERO-EDIT"]


def test_sealed_component_code_directory_is_its_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    base_repo(repo_root)

    write(repo_root / "specs" / "components" / "baz" / "component.md",
          component_md("baz", realizes=["P-SEALED"], sealed=True,
                       source_path="pipeline/baz/"))
    write(repo_root / "pipeline" / "baz" / "baz.py", "SEALED_VALUE = 42\n")
    assert not (repo_root / "gen" / "baz").exists()

    write(repo_root / "specs" / "product" / "sealed.md",
          capability_md("P-SEALED", "Sealed"))

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root, judge=None, test_author=injected_test_author
    )

    assert report_keys(report) == ["P-SEALED"]
    entry = report_entry(report, "P-SEALED")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    for scenario in scenarios:
        assert field(scenario, "id") == "CS-SEALED-001"
        assert field(scenario, "result") == "pass", scenario
    assert field(entry, "overall") == "pass"