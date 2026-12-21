# hotdocs-criterion: sha256:468eb33554c211a7b7805d1eece802a3aa600ef47aca62ffa8d4da2b89343af9
import shutil
from pathlib import Path

import pytest

import kind_python


CALC_SRC = (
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

PKG_INIT_SRC = (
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

EXPECTED_PKG_AFTER_20 = "def sign(n):\n    return -1 if n >= 0 else 1"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _make_fixture(tmp_path: Path) -> Path:
    src = tmp_path / "src" / "calc"
    _write(src / "calc.py", CALC_SRC)
    _write(src / "pkg" / "__init__.py", PKG_INIT_SRC)
    return src


def _fresh_copy(src: Path, tmp_path: Path, name: str) -> Path:
    dst = tmp_path / name / "calc"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst)
    return dst


def test_ac_kpy_010_apply_site_rewrites_one_site(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    src = _make_fixture(tmp_path)

    # First scenario: sites[11]
    d = _fresh_copy(src, tmp_path, "copy1")
    pkg_before = (d / "pkg" / "__init__.py").read_text(encoding="utf-8")
    sites = kind_python.strength_sites(d)
    kind_python.apply_site(d, sites[11])
    assert (d / "calc.py").read_text(encoding="utf-8") == EXPECTED_CALC_AFTER_11
    assert (d / "pkg" / "__init__.py").read_text(encoding="utf-8") == pkg_before

    # Second scenario: fresh copy, sites[20]
    d2 = _fresh_copy(src, tmp_path, "copy2")
    calc_before = (d2 / "calc.py").read_text(encoding="utf-8")
    sites2 = kind_python.strength_sites(d2)
    kind_python.apply_site(d2, sites2[20])
    assert (d2 / "pkg" / "__init__.py").read_text(encoding="utf-8") == EXPECTED_PKG_AFTER_20
    assert (d2 / "calc.py").read_text(encoding="utf-8") == calc_before

    # Invalid sites raise ValueError and leave calc.py unchanged
    with pytest.raises(ValueError):
        kind_python.apply_site(d2, dict(sites2[0], index=99))
    assert (d2 / "calc.py").read_text(encoding="utf-8") == calc_before

    with pytest.raises(ValueError):
        kind_python.apply_site(
            d2, dict(sites2[0], description="calc.py:5: x -> y")
        )
    assert (d2 / "calc.py").read_text(encoding="utf-8") == calc_before