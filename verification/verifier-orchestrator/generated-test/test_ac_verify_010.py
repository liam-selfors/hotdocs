# hotdocs-criterion: sha256:64557442cf09772bd116c9f45c0597e76a593c8060edd0c6daf9430bd18ee32c
"""AC-VERIFY-010: a generated-test criterion with no cached test and no
test_author configured is recorded as fail (failure_origin "test"), never
skipped, and the overall verdict is fail (R-VERIFY-010)."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source(log_path):
    return (
        "import json\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-WIDGET-001',\n"
        "        'criterion_text': 'Given a widget\\nWhen bar_value is called\\nThen it returns 1',\n"
        "        'requirement_text': 'R-WIDGET-001: bar_value MUST return 1.',\n"
        "        'interface': 'bar_value() -> int',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root):
    repo_root = Path(repo_root)
    comp = repo_root / "specs" / "components" / "widget"

    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Returns a widget value.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** — `bar_value()` MUST return `1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar_value() -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a widget module\n"
        "When bar_value is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [widget-team]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "Users get a widget value.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")

    write(
        repo_root / "gen" / "widget" / "widget.py",
        "def bar_value():\n"
        "    return 1\n",
    )

    assembler_log = repo_root / "assembler.log"
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(assembler_log),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    return repo_root


def test_generated_test_without_cache_or_author_fails(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")

    cached = (
        repo_root / "verification" / "widget" / "generated-test" / "test_ac_widget_001.py"
    )
    assert not cached.exists()

    report = verifier_orchestrator.verify("comp-widget", repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-WIDGET-001"]
    assert len(matching) == 1, criteria
    criterion = matching[0]

    assert field(criterion, "kind") == "generated-test"
    assert field(criterion, "result") == "fail"
    assert field(criterion, "result") != "skipped"
    assert field(criterion, "failure_origin") == "test"
    # test_author was never called, so no test_authoring record.
    assert not has_field(criterion, "test_authoring")

    assert field(report, "overall") == "fail"

    # Nothing was written as a committed test.
    assert not cached.exists()