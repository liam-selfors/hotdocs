# hotdocs-criterion: sha256:3513759934a912450e6d01a148b478f54b7e55c8604d1d7717b0e6574db03ed9
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


FULL_SOURCE = (
    "import json\n"
    "import your_module_here\n"
    "from slugify import slugify\n"
    "try:\n"
    "    import nosuchpkg_optional\n"
    "except ImportError:\n"
    "    nosuchpkg_optional = None\n"
    "\n"
    "def test_a():\n"
    "    assert slugify('A') == 'a'\n"
)


def _unknown_imports(report):
    findings = field(report, "findings")
    return [f for f in findings if field(f, "kind") == "unknown_import"]


def test_unresolvable_import_reported_with_line_and_message():
    report = test_probe.probe(FULL_SOURCE, {}, "slugify")
    assert field(report, "ok") is False
    unknown = _unknown_imports(report)
    assert len(unknown) == 1, field(report, "findings")
    finding = unknown[0]
    assert field(finding, "line") == 2
    assert field(finding, "message") == "cannot import 'your_module_here'"


def test_source_without_unresolvable_import_has_no_unknown_import():
    lines = FULL_SOURCE.split("\n")
    del lines[1]
    source = "\n".join(lines)
    assert "your_module_here" not in source
    report = test_probe.probe(source, {}, "slugify")
    unknown = _unknown_imports(report)
    assert unknown == [], field(report, "findings")


def test_relative_stdlib_dotted_and_guarded_imports_not_reported():
    source = (
        "from . import helpers\n"
        "from os import path\n"
        "import xml.etree.ElementTree\n"
        "try:\n"
        "    import yaml_nonexistent_q\n"
        "except (OSError, ImportError):\n"
        "    yaml_nonexistent_q = None\n"
        "\n"
        "def test_sep():\n"
        "    assert isinstance(path.sep, str)\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    unknown = _unknown_imports(report)
    assert unknown == [], field(report, "findings")