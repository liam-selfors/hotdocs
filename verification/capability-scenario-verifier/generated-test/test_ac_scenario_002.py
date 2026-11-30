# hotdocs-criterion: sha256:71d2e3b354c9b5b3eb5139348f783ca92ea6a906e81231b2eeb2bf9be8e35e9c
import json
import os
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def _plant_common(repo_root):
    # The python adapter every synthetic repo_root plants.
    _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        "import sys\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\"ok\": True, \"reason\": \"\", \"versions\": {}, \"lockfile_sha256\": None,\n"
        "            \"interpreter\": sys.executable}\n",
    )
    # Fake test-author, matching author_test(bundle, model, seed=, repo_root=, llm_backend=).
    _write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    cid = bundle['criterion_id']\n"
        "    name = 'test_' + cid.lower().replace('-', '_') + '.py'\n"
        "    return {\n"
        "        'component_id': bundle.get('component_id'),\n"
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
    # Fake llm-endpoint, matching complete(prompt, model, backend=).
    _write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'PASS', 'model': model, 'backend': 'fake', 'model_call_error': None}\n",
    )


def _component(repo_root, slug, realizes=None, sealed=False, source_path=None):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + slug.capitalize() + " component",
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
    lines.append("# " + slug)
    lines.append("")
    _write(repo_root / "specs" / "components" / slug / "component.md", "\n".join(lines) + "\n")


def _capability(repo_root, name, pid, scenario_id, kind, gherkin_lines):
    text = (
        "---\n"
        "id: " + pid + "\n"
        "title: " + name + " capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# " + pid + "\n"
        "\n"
        "### " + scenario_id + "\n"
        "\n"
        "Covers: " + pid + "\n"
        "Kind: " + kind + "\n"
        "\n"
        "```gherkin\n"
        + "\n".join(gherkin_lines) + "\n"
        "```\n"
    )
    _write(repo_root / "specs" / "product" / (name + ".md"), text)


def _report_keys(report):
    if isinstance(report, dict):
        return set(report.keys())
    return set(dict(report).keys())


def _report_entry(report, key):
    return report[key] if isinstance(report, dict) else dict(report)[key]


def test_report_keys_only_capabilities_realized_by_blast_radius(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_common(repo_root)

    _component(repo_root, "foo", realizes=["P-ZERO-EDIT"])
    _write(repo_root / "gen" / "foo" / "foo.py", "VALUE = 1\n")
    _component(repo_root, "bar")
    _write(repo_root / "gen" / "bar" / "bar.py", "VALUE = 2\n")

    _capability(
        repo_root, "zero-edit", "P-ZERO-EDIT", "CS-ZERO-EDIT-001", "llm-judge",
        ["Given a cached component", "When it is regenerated", "Then nothing is edited"],
    )
    _capability(
        repo_root, "unrelated", "P-UNRELATED", "CS-UNRELATED-001", "llm-judge",
        ["Given anything", "When something happens", "Then it is unrelated"],
    )

    log = tmp_path / "judge.log"

    def judge(bundle):
        sid = bundle["scenario_id"] if isinstance(bundle, dict) else getattr(bundle, "scenario_id")
        with open(log, "a") as fh:
            fh.write(str(sid) + "\n")
        return {"result": "pass", "rationale": "ok"}

    def test_author(bundle):
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-X/generated-test/test_cs_x_001.py",
                "content": "def test_x():\n    assert True\n",
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-foo", "comp-bar"], repo_root, judge=judge, test_author=test_author
    )

    assert _report_keys(report) == {"P-ZERO-EDIT"}
    if log.exists():
        called = log.read_text().split()
        assert not any(s.startswith("CS-UNRELATED") for s in called)


def test_sealed_component_code_directory_is_source_path(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_common(repo_root)

    _component(repo_root, "baz", realizes=["P-SEALED"], sealed=True, source_path="pipeline/baz/")
    _write(repo_root / "pipeline" / "baz" / "baz_sealed_core.py", "SEALED_VALUE = 42\n")
    assert not (repo_root / "gen" / "baz").exists()

    _capability(
        repo_root, "sealed", "P-SEALED", "CS-SEALED-001", "generated-test",
        ["Given the sealed component", "When its module is imported", "Then its value is 42"],
    )

    content = (
        "import baz_sealed_core\n"
        "\n"
        "\n"
        "def test_sealed_import():\n"
        "    assert baz_sealed_core.SEALED_VALUE == 42\n"
    )
    log = tmp_path / "author.log"

    def test_author(bundle):
        sid = bundle["scenario_id"] if isinstance(bundle, dict) else getattr(bundle, "scenario_id")
        with open(log, "a") as fh:
            fh.write(str(sid) + "\n")
        return {
            "model_call_error": None,
            "file": {
                "path": "verification/capabilities/P-SEALED/generated-test/test_cs_sealed_001.py",
                "content": content,
            },
        }

    report = capability_scenario_verifier.run_capability_scenarios(
        ["comp-baz"], repo_root, judge=None, test_author=test_author
    )

    assert _report_keys(report) == {"P-SEALED"}
    entry = _report_entry(report, "P-SEALED")
    scenarios = list(field(entry, "scenarios"))
    assert len(scenarios) == 1
    sc = scenarios[0]
    assert field(sc, "id") == "CS-SEALED-001"
    assert field(sc, "result") == "pass", sc
    assert field(entry, "overall") == "pass"
    assert log.exists() and "CS-SEALED-001" in log.read_text().split()