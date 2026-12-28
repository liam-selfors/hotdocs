# hotdocs-criterion: sha256:19df9baa333e2a59c95e2e0f0cc6c6107e3f6e96e23e0ac055afbcd1a495ff3e
"""AC-PROBE-004: probe compares each fake's parameter count with the
interface it stands in for (R-PROBE-004)."""

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


BUNDLE = {
    "dependency_interfaces": {
        "comp-bar": (
            "bar_get(key: str, default: dict[str, str]) -> str\n"
            "bar_put(*, key: str) -> None"
        )
    }
}


def _findings(report):
    return list(field(report, "findings"))


def _mismatches(report):
    return [
        f for f in _findings(report)
        if field(f, "kind") == "fake_signature_mismatch"
    ]


def _defs(bar_get_def):
    return [
        "import slugify as target",
        "",
        "",
        bar_get_def,
        "    return 'v'",
        "",
        "",
        "def bar_put(key):",
        "    return None",
        "",
        "",
        "def other(a, b, c):",
        "    return None",
        "",
        "",
        "alias = bar_get",
        "",
        "",
    ]


def _source(lines):
    return "\n".join(lines) + "\n"


def test_monkeypatch_installed_alias_mismatch_is_one_finding():
    lines = _defs("def bar_get(key):") + [
        "def test_install(monkeypatch):",
        "    monkeypatch.setattr(target, 'bar_get', alias)",
        "    monkeypatch.setattr(target, 'bar_put', bar_put)",
    ]
    expected_line = lines.index("def bar_get(key):") + 1
    report = test_probe.probe(_source(lines), BUNDLE, "slugify")
    mismatches = _mismatches(report)
    assert len(mismatches) == 1, _findings(report)
    finding = mismatches[0]
    assert field(finding, "line") == expected_line
    assert field(finding, "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_setattr_and_attribute_assignment_give_same_one_finding():
    lines = _defs("def bar_get(key):") + [
        "def test_install(monkeypatch):",
        "    setattr(target, 'bar_get', alias)",
        "    target.bar_put = bar_put",
        "    monkeypatch.setattr(target, 'other', other)",
    ]
    expected_line = lines.index("def bar_get(key):") + 1
    report = test_probe.probe(_source(lines), BUNDLE, "slugify")
    mismatches = _mismatches(report)
    assert len(mismatches) == 1, _findings(report)
    finding = mismatches[0]
    assert field(finding, "line") == expected_line
    assert field(finding, "message") == (
        "bar_get takes 1 parameters; the interface of comp-bar gives 2"
    )


def test_star_args_fake_satisfies_any_count():
    lines = _defs("def bar_get(*args):") + [
        "def test_install(monkeypatch):",
        "    monkeypatch.setattr(target, 'bar_get', alias)",
        "    monkeypatch.setattr(target, 'bar_put', bar_put)",
    ]
    report = test_probe.probe(_source(lines), BUNDLE, "slugify")
    assert _mismatches(report) == [], _findings(report)


def test_helper_installed_nowhere_is_not_a_fake():
    lines = [
        "import slugify as target",
        "",
        "",
        "def bar_get():",
        "    return 'v'",
        "",
        "",
        "def test_helper():",
        "    assert bar_get() == 'v'",
        "    assert target is not None",
    ]
    report = test_probe.probe(_source(lines), BUNDLE, "slugify")
    assert _mismatches(report) == [], _findings(report)


def test_fake_in_string_literal_is_checked_at_its_line():
    bundle = {
        "dependency_interfaces": {
            "comp-bar": (
                "bar_get(a: int, /, b: dict[str, tuple[int, int]], *, c: str)"
                " -> str"
            )
        }
    }
    lines = [
        "import slugify as target",           # 1
        "",                                   # 2
        "",                                   # 3
        "def bar_get(a, b, *, c):",           # 4
        "    return 'v'",                     # 5
        "",                                   # 6
        "",                                   # 7
        "x = y = bar_get",                    # 8
        "",                                   # 9
        'FAKE = """',                         # 10
        "import json",                        # 11
        "def bar_get(a, b):",                 # 12
        "    return 'v'",                     # 13
        '"""',                                # 14
        "",                                   # 15
        "",                                   # 16
        "def test_install(monkeypatch):",     # 17
        "    monkeypatch.setattr(target, 'bar_get', bar_get)",  # 18
        "    assert FAKE and x is y",         # 19
    ]
    assert lines[9].startswith('FAKE = """')
    assert lines[11] == "def bar_get(a, b):"
    report = test_probe.probe(_source(lines), bundle, "slugify")
    mismatches = _mismatches(report)
    assert len(mismatches) == 1, _findings(report)
    finding = mismatches[0]
    assert field(finding, "line") == 12
    assert field(finding, "message") == (
        "bar_get takes 2 parameters; the interface of comp-bar gives 3"
    )