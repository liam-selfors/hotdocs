# hotdocs-criterion: sha256:2ef6c271e0d477cbb4743a55116a85f4c8037fee03a34afb5d3e80bb3340ec52
import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SOURCE = (
    "import os\n"
    "from slugify import slugify\n"
    "\n"
    "def test_a():\n"
    "    assert slugify(tmp_dir) == 'x'\n"
)


def test_ac_probe_002_undefined_name_is_the_only_finding():
    report = test_probe.probe(SOURCE, {}, "slugify")

    assert field(report, "ok") is False

    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings

    finding = findings[0]
    assert field(finding, "kind") == "undefined_name"
    assert field(finding, "severity") == "error"
    assert field(finding, "line") == 5
    assert field(finding, "message") == "undefined name 'tmp_dir'"


def test_ac_probe_002_unused_import_gives_no_finding():
    report = test_probe.probe(SOURCE, {}, "slugify")

    findings = list(field(report, "findings"))
    kinds = [field(f, "kind") for f in findings]
    assert kinds == ["undefined_name"]
    for f in findings:
        assert "os" not in field(f, "message").replace("tmp_dir", "")


def test_ac_probe_002_to_dict_agrees():
    report = test_probe.probe(SOURCE, {}, "slugify")
    data = report.to_dict()

    assert data["ok"] is False
    assert data["findings"] == [
        {
            "kind": "undefined_name",
            "severity": "error",
            "line": 5,
            "message": "undefined name 'tmp_dir'",
        }
    ]