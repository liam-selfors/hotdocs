# hotdocs-criterion: sha256:c6efd4df4e31e84140a420e0d166514e2e6cac8fbaa791e6a77c0f503b5a2e8f
import shutil

import pytest

import kind_python


CALC_PY = (
    '"""Calculator: a < b and True are prose here."""\n'
    "\n"
    "\n"
    "def check(a, b, xs):\n"
    "    flags = [a == b, a != b, a < b, a >= b, a > b, a <= b]\n"
    "    flags += [a is None, a is not None, a in xs, a not in xs]\n"
    "    return flags, 0 < a < 10\n"
    "\n"
    "\n"
    "def combine(a, b):\n"
    "    def inner(x):\n"
    "        return x * 2 / 4\n"
    "\n"
    "    return (a and b or inner(a + b - 1) // 3 % 2, True, False)\n"
)

PKG_INIT_PY = (
    "def sign(n):\n"
    "    return -1 if n < 0 else 1\n"
)

EXPECTED_CALC_AFTER_11 = (
    '"""Calculator: a < b and True are prose here."""\n\ndef check(a, b, xs):\n'
    "    flags = [a == b, a != b, a < b, a >= b, a > b, a <= b]\n"
    "    flags += [a is None, a is not None, a in xs, a not in xs]\n"
    "    return (flags, 0 < a < 10)\n\ndef combine(a, b):\n\n    def inner(x):\n"
    "        return x * 2 / 4\n"
    "    return ((a and b) and inner(a + b - 1) // 3 % 2, True, False)"
)

EXPECTED_INIT_AFTER_20 = "def sign(n):\n    return -1 if n >= 0 else 1"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture(tmp_path):
    src = tmp_path / "template" / "calc"
    _write(src / "calc.py", CALC_PY)
    _write(src / "pkg" / "__init__.py", PKG_INIT_PY)
    return src


def _fresh_copy(src, tmp_path, name):
    dst = tmp_path / name / "calc"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst)
    return dst


def test_ac_kpy_010_apply_site_calc(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    src = _fixture(tmp_path)
    d = _fresh_copy(src, tmp_path, "first")
    init_before = (d / "pkg" / "__init__.py").read_bytes()

    sites = kind_python.strength_sites(d)
    kind_python.apply_site(d, sites[11])

    assert (d / "calc.py").read_text(encoding="utf-8") == EXPECTED_CALC_AFTER_11
    assert (d / "pkg" / "__init__.py").read_bytes() == init_before


def test_ac_kpy_010_apply_site_pkg_and_rejections(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    src = _fixture(tmp_path)
    d = _fresh_copy(src, tmp_path, "second")
    calc_before = (d / "calc.py").read_bytes()

    sites = kind_python.strength_sites(d)
    kind_python.apply_site(d, sites[20])

    assert (d / "pkg" / "__init__.py").read_text(encoding="utf-8") == EXPECTED_INIT_AFTER_20
    assert (d / "calc.py").read_bytes() == calc_before

    with pytest.raises(ValueError):
        kind_python.apply_site(d, dict(sites[0], index=99))
    assert (d / "calc.py").read_bytes() == calc_before

    with pytest.raises(ValueError):
        kind_python.apply_site(d, dict(sites[0], description="calc.py:5: x -> y"))
    assert (d / "calc.py").read_bytes() == calc_before