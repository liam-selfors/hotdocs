# hotdocs-criterion: sha256:e74dba6dc1cc3d90fb9e60619de9ab33c30c2e0ecc4f5f27d33c973bdfe31294
import importlib.util
import sys

import pytest

import test_probe


SOURCE = (
    "import slugify\n"
    "import url_tools\n"
    "\n"
    "def test_a():\n"
    "    assert url_tools.join(slugify.slugify('A')) == 'a'\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _require_unresolvable():
    for part in ("slugify", "url_tools"):
        if part in sys.stdlib_module_names:
            pytest.skip(part + " is a standard-library module here")
        if importlib.util.find_spec(part) is not None:
            pytest.skip(part + " is importable in this environment")


def test_every_listed_module_name_resolves():
    _require_unresolvable()
    report = test_probe.probe(SOURCE, {}, ["slugify", "url_tools"])
    findings = field(report, "findings")
    kinds = [field(f, "kind") for f in findings]
    assert "unknown_import" not in kinds, findings
    assert field(report, "ok") is True, findings
    assert field(report, "tests_run") == 1, findings
    assert field(report, "tests_reached") == 1, findings


def test_string_module_name_leaves_other_import_unknown():
    _require_unresolvable()
    report = test_probe.probe(SOURCE, {}, "slugify")
    findings = field(report, "findings")
    assert field(report, "ok") is False, findings
    unknown = [f for f in findings if field(f, "kind") == "unknown_import"]
    assert len(unknown) == 1, findings
    assert field(unknown[0], "line") == 2
    assert field(unknown[0], "message") == "cannot import 'url_tools'"