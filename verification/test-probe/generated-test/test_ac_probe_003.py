# hotdocs-criterion: sha256:9481481da453975d191d8a58e2231d2e794de16e9d02ecf76897a27fd486f6f4
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def finding_field(finding, name):
    return finding[name] if isinstance(finding, dict) else getattr(finding, name)


SOURCE_LINES = [
    "import json",
    "import your_module_here",
    "from slugify import slugify",
    "try:",
    "    import nosuchpkg_optional",
    "except ImportError:",
    "    nosuchpkg_optional = None",
    "",
    "def test_a():",
    "    assert slugify('A') == 'a'",
]

SOURCE = (
    "import json\nimport your_module_here\nfrom slugify import slugify\ntry:\n"
    "    import nosuchpkg_optional\nexcept ImportError:\n"
    "    nosuchpkg_optional = None\n\ndef test_a():\n"
    "    assert slugify('A') == 'a'\n"
)


def unknown_imports(report):
    findings = field(report, "findings")
    return [f for f in findings if finding_field(f, "kind") == "unknown_import"]


def test_unknown_import_reported_once_with_line_and_message():
    assert SOURCE == "\n".join(SOURCE_LINES) + "\n"
    report = test_probe.probe(SOURCE, {}, "slugify")
    assert field(report, "ok") is False
    unknown = unknown_imports(report)
    assert len(unknown) == 1
    assert finding_field(unknown[0], "line") == 2
    assert finding_field(unknown[0], "message") == "cannot import 'your_module_here'"


def test_source_without_second_line_has_no_unknown_import():
    lines = SOURCE.split("\n")
    del lines[1]
    source = "\n".join(lines)
    assert "your_module_here" not in source
    report = test_probe.probe(source, {}, "slugify")
    assert unknown_imports(report) == []


def test_relative_stdlib_and_guarded_imports_are_not_reported():
    source = (
        "from . import helpers\n"
        "from os import path\n"
        "import xml.etree.ElementTree\n"
        "try:\n"
        "    import yaml_nonexistent_q\n"
        "except (OSError, ImportError):\n"
        "    yaml_nonexistent_q = None\n"
        "\n"
        "\n"
        "def test_sep():\n"
        "    assert path.sep\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    assert unknown_imports(report) == []