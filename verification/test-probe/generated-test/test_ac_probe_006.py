# hotdocs-criterion: sha256:0c1b6114e5452dcc8e640aaf3bc8401d51e1e124a4d83cb3189e0e16ef7e1c7c
import os
import tempfile

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _temp_dirs():
    base = tempfile.gettempdir()
    names = set()
    for name in os.listdir(base):
        if os.path.isdir(os.path.join(base, name)):
            names.add(name)
    return names


def test_clean_source_reaches_stub_and_leaves_no_temp_dir():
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
    added = after - before
    assert added == set(), "probe left directories behind: " + repr(sorted(added))


def test_findings_ordered_by_check_and_to_dict_shape():
    source = (
        "import zz_no_such_module_q\n\ndef test_x():\n    assert undefined_q == 1\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = list(field(report, "findings"))
    kinds = [field(f, "kind") for f in findings]

    assert "undefined_name" in kinds
    assert "unknown_import" in kinds
    undefined_idx = kinds.index("undefined_name")
    unknown_idx = kinds.index("unknown_import")
    assert undefined_idx < unknown_idx

    assert field(findings[undefined_idx], "line") == 4
    assert field(findings[unknown_idx], "line") == 1
    assert field(report, "ok") is False

    as_dict = report.to_dict()
    assert isinstance(as_dict, dict)
    entries = as_dict["findings"]
    assert isinstance(entries, list)
    assert len(entries) == len(findings)
    for entry in entries:
        assert isinstance(entry, dict)
        for key in ("kind", "severity", "line", "message"):
            assert key in entry


def test_same_line_undefined_names_ordered_by_message():
    source = (
        "\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert zeta_q == alpha_q\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = list(field(report, "findings"))
    undefined = [f for f in findings if field(f, "kind") == "undefined_name"]

    assert [field(f, "line") for f in undefined] == [5, 5]
    assert [field(f, "message") for f in undefined] == [
        "undefined name 'alpha_q'",
        "undefined name 'zeta_q'",
    ]