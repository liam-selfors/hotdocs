# hotdocs-criterion: sha256:00a859152800e7d22eb04691532e486b8feb5f23841fdbc4781ad7b1840c740c
import os
import sys

import test_probe


SOURCE = (
    "import wraponly_pkg\n"
    "import slugify\n"
    "\n"
    "\n"
    "def test_w():\n"
    "    assert slugify.slugify('x') == 'x'\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_wrapper(tmp_path):
    w = tmp_path
    site = w / "site"
    site.mkdir()
    (site / "wraponly_pkg.py").write_text("")
    pywrap = w / "pywrap"
    content = (
        "#!/bin/sh\n"
        + 'PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}'
        + str(w)
        + '/site" exec \''
        + sys.executable
        + '\' "$@"\n'
    )
    pywrap.write_text(content)
    os.chmod(str(pywrap), 0o755)
    return str(pywrap)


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
    assert finding["kind"] == "unknown_import"
    assert finding["line"] == 1
    assert finding["message"] == "cannot import 'wraponly_pkg'"
    assert finding["severity"] == "error"