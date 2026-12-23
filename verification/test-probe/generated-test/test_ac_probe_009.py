# hotdocs-criterion: sha256:603f4c45dd4c60c544a66e0fcefdf3b517bdbe0ca267b68ae967b71fc91a0c48
import os
import stat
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


def _plant_wrapper(tmp_path):
    w = tmp_path
    site = w / "site"
    site.mkdir()
    (site / "wraponly_pkg.py").write_text("")
    pywrap = w / "pywrap"
    text = (
        "#!/bin/sh\n"
        + 'PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}'
        + str(w)
        + '/site" exec \''
        + sys.executable
        + '\' "$@"\n'
    )
    pywrap.write_text(text)
    os.chmod(str(pywrap), 0o755)
    assert os.stat(str(pywrap)).st_mode & stat.S_IXUSR
    return str(pywrap)


def test_wrapper_interpreter_resolves_its_own_imports(tmp_path):
    interpreter = _plant_wrapper(tmp_path)

    report = test_probe.probe(SOURCE, {}, "slugify", interpreter=interpreter)

    findings = field(report, "findings")
    assert findings == [], findings
    assert field(report, "ok") is True
    assert field(report, "tests_run") == 1
    assert field(report, "tests_reached") == 1


def test_default_interpreter_cannot_import_wraponly_pkg(tmp_path):
    _plant_wrapper(tmp_path)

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