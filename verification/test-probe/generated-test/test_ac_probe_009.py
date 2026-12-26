# hotdocs-criterion: sha256:5eaae158c44ae077d5553a8352767a13408f42ae3f8c3ac7775495585e28eb14
import os
import sys

import test_probe


SOURCE = "import wraponly_pkg\nimport slugify\n\n\ndef test_w():\n    assert slugify.slugify('x') == 'x'\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_wrapper(w):
    site = w / "site"
    site.mkdir()
    (site / "wraponly_pkg.py").write_text("")
    wrapper = w / "pywrap"
    text = (
        "#!/bin/sh\n"
        + 'PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}'
        + str(site)
        + '" exec '
        + "'"
        + sys.executable
        + "'"
        + ' "$@"\n'
    )
    wrapper.write_text(text)
    os.chmod(wrapper, 0o755)
    return str(wrapper)


def test_wrapper_interpreter_resolves_its_own_imports(tmp_path):
    interpreter = make_wrapper(tmp_path)
    report = test_probe.probe(SOURCE, {}, "slugify", interpreter=interpreter)
    findings = field(report, "findings")
    assert findings == [], findings
    assert field(report, "ok") is True
    assert field(report, "tests_run") == 1
    assert field(report, "tests_reached") == 1


def test_default_interpreter_cannot_import_wrapper_only_package(tmp_path):
    make_wrapper(tmp_path)
    report = test_probe.probe(SOURCE, {}, "slugify")
    assert field(report, "ok") is False
    findings = field(report, "findings")
    assert isinstance(findings, list)
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "unknown_import"
    assert field(finding, "severity") == "error"
    assert field(finding, "line") == 1
    assert field(finding, "message") == "cannot import 'wraponly_pkg'"