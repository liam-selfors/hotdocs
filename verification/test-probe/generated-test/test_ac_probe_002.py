# hotdocs-criterion: sha256:304a936a11560ae0c5cad00e23a15cc9d876122a31827c5061428374b046ca9a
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
    messages = [field(f, "message") for f in findings]
    assert not any("os" in m and "imported" in m for m in messages)