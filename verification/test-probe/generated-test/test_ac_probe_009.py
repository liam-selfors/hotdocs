# hotdocs-criterion: sha256:05d6e8c9ed354e147242746acfd732329bf645d72399cab074ed491b1a6c7e98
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
    site.mkdir(parents=True, exist_ok=True)
    (site / "wraponly_pkg.py").write_text("")
    wrapper = w / "pywrap"
    script = (
        "#!/bin/sh\n"
        + 'PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}'
        + str(site)
        + '" exec \''
        + sys.executable
        + '\' "$@"\n'
    )
    wrapper.write_text(script)
    os.chmod(str(wrapper), 0o755)
    return str(wrapper)


def test_wrapper_interpreter_resolves_wrapper_only_import(tmp_path):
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
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "unknown_import"
    assert field(finding, "line") == 1
    assert field(finding, "message") == "cannot import 'wraponly_pkg'"