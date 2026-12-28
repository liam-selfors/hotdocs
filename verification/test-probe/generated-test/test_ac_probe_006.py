# hotdocs-criterion: sha256:f3cc2d73e738dc28085a96bc33dbb7c82fc77fc19102b97dc19df1b087f97883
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


def test_clean_pass_and_no_leftover_temp_dir():
    source = (
        "import slugify\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    assert slugify.slugify(" + repr("A") + ") == " + repr("a") + "\n"
    )
    before = _temp_dirs()
    report = test_probe.probe(source, {}, "slugify")
    after = _temp_dirs()

    assert field(report, "ok") is True
    assert field(report, "findings") == []
    assert field(report, "tests_run") == 1
    assert field(report, "tests_reached") == 1
    added = after - before
    assert added == set(), "probe left directories behind: " + repr(sorted(added))


def test_findings_ordered_by_check_and_to_dict_shape():
    source = (
        "import zz_no_such_module_q\n"
        "\n"
        "def test_x():\n"
        "    assert undefined_q == 1\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = field(report, "findings")
    kinds = [f["kind"] for f in findings]

    assert "undefined_name" in kinds
    assert "unknown_import" in kinds
    undefined_index = kinds.index("undefined_name")
    unknown_index = kinds.index("unknown_import")
    assert undefined_index < unknown_index

    assert findings[undefined_index]["line"] == 4
    assert findings[unknown_index]["line"] == 1
    assert field(report, "ok") is False

    as_dict = report.to_dict()
    assert isinstance(as_dict, dict)
    dict_findings = as_dict["findings"]
    assert isinstance(dict_findings, list)
    assert len(dict_findings) == len(findings)
    for entry in dict_findings:
        assert isinstance(entry, dict)
        assert set(entry.keys()) == {"kind", "severity", "line", "message"}
    assert [e["kind"] for e in dict_findings] == kinds


def test_same_line_findings_ordered_by_message():
    source = (
        "import slugify\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert zeta_q == alpha_q\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = field(report, "findings")
    undefined = [f for f in findings if f["kind"] == "undefined_name"]

    assert len(undefined) == 2
    assert all(f["line"] == 5 for f in undefined)
    assert [f["message"] for f in undefined] == [
        "undefined name 'alpha_q'",
        "undefined name 'zeta_q'",
    ]
    assert field(report, "ok") is False