# hotdocs-criterion: sha256:a132b68ad534ac8ec2941888083b15d86c71945c4234651f2725a38c1e50ecc1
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


def test_reaching_test_gives_clean_report_and_leaves_no_temp_dir():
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
        "import zz_no_such_module_q\n"
        "\n"
        "def test_x():\n"
        "    assert undefined_q == 1\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = list(field(report, "findings"))
    kinds = [field(f, "kind") for f in findings]

    assert "undefined_name" in kinds
    assert "unknown_import" in kinds
    undefined_index = next(
        i for i, f in enumerate(findings)
        if field(f, "kind") == "undefined_name" and field(f, "line") == 4
    )
    unknown_index = next(
        i for i, f in enumerate(findings)
        if field(f, "kind") == "unknown_import" and field(f, "line") == 1
    )
    assert unknown_index > undefined_index
    for i, f in enumerate(findings):
        if field(f, "kind") == "unknown_import":
            assert i > undefined_index

    data = report.to_dict()
    assert isinstance(data, dict)
    assert isinstance(data["findings"], list)
    assert len(data["findings"]) == len(findings)
    assert len(data["findings"]) >= 2
    for entry in data["findings"]:
        assert isinstance(entry, dict)
        assert set(entry.keys()) == {"kind", "severity", "line", "message"}


def test_same_line_undefined_names_ordered_by_message():
    source = (
        "x = 1\n"
        "\n"
        "\n"
        "def test_x():\n"
        "    assert zeta_q == alpha_q\n"
    )
    report = test_probe.probe(source, {}, "slugify")
    findings = list(field(report, "findings"))
    undefined = [f for f in findings if field(f, "kind") == "undefined_name"]
    messages = [field(f, "message") for f in undefined]

    assert len(undefined) == 2
    for f in undefined:
        assert field(f, "line") == 5
    assert messages == ["undefined name 'alpha_q'", "undefined name 'zeta_q'"]