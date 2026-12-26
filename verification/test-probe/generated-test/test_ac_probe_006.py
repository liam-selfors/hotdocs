# hotdocs-criterion: sha256:5b7a5c5db4aca051d78cf20ed0fe4a03fc904c00d87a5abad0957e1a85f9d365
import os
import tempfile

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _temp_dirs():
    root = tempfile.gettempdir()
    names = set()
    for name in os.listdir(root):
        if os.path.isdir(os.path.join(root, name)):
            names.add(name)
    return names


def test_clean_probe_has_no_findings_and_leaves_no_temp_dir():
    source = (
        "import slugify\n"
        "\n"
        "\n"
        "def test_lowercases():\n"
        "    assert slugify.slugify(" + repr("A") + ") == " + repr("a") + "\n"
    )
    before = _temp_dirs()
    report = test_probe.probe(source, {}, "slugify")
    after = _temp_dirs()

    assert field(report, "ok") is True
    assert list(field(report, "findings")) == []
    assert field(report, "tests_run") == 1
    assert field(report, "tests_reached") == 1

    added = sorted(name for name in after - before if name.startswith("tmp"))
    assert added == [], "probe left temporary directories: " + repr(added)


def test_findings_ordered_by_check_and_to_dict_shape():
    source = "import zz_no_such_module_q\n\ndef test_x():\n    assert undefined_q == 1\n"
    report = test_probe.probe(source, {}, "slugify")

    findings = list(field(report, "findings"))
    kinds = [field(f, "kind") for f in findings]
    assert "undefined_name" in kinds, findings
    assert "unknown_import" in kinds, findings

    undefined_index = kinds.index("undefined_name")
    unknown_index = kinds.index("unknown_import")
    assert undefined_index < unknown_index, findings

    undefined = findings[undefined_index]
    unknown = findings[unknown_index]
    assert field(undefined, "line") == 4
    assert field(unknown, "line") == 1

    data = report.to_dict()
    assert isinstance(data, dict)
    assert isinstance(data["findings"], list)
    assert len(data["findings"]) == len(findings)
    for entry in data["findings"]:
        assert isinstance(entry, dict)
        assert set(entry.keys()) == {"kind", "severity", "line", "message"}, entry


def test_same_line_findings_ordered_by_message():
    source = (
        "import slugify\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert zeta_q == alpha_q\n"
    )
    report = test_probe.probe(source, {}, "slugify")

    findings = list(field(report, "findings"))
    undefined = [f for f in findings if field(f, "kind") == "undefined_name"]
    assert len(undefined) == 2, findings
    for f in undefined:
        assert field(f, "line") == 5
    messages = [field(f, "message") for f in undefined]
    assert messages == [
        "undefined name " + repr("alpha_q"),
        "undefined name " + repr("zeta_q"),
    ], messages