# hotdocs-criterion: sha256:0133fea807bcdb8d4d6dbf1c0aacfa3df61668d28b9a3c1761042a1148154c08
import shutil

import pytest

import kind_python


# AC-KPY-009's fixture: a code directory holding calc.py and pkg/__init__.py.
# Only the parsed tree of each file determines its sites and what
# apply_site writes, so these sources fix the sites this criterion uses.
# The order is: calc.py's 20 sites (0-19), then pkg/__init__.py's sites.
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
    "    return a and b or inner(a + b - 1) // 3 % 2, True, False\n"
)

PKG_INIT_SRC = (
    "def sign(n):\n"
    "    return -1 if n < 0 else 1\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def pristine(tmp_path):
    src = tmp_path / "pristine" / "calc"
    write(src / "calc.py", CALC_SRC)
    write(src / "pkg" / "__init__.py", PKG_INIT_SRC)
    return src


def fresh_copy(pristine, tmp_path, name):
    dst = tmp_path / name / "calc"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(pristine, dst)
    return dst


def test_ac_kpy_010_apply_site_index_11(monkeypatch, tmp_path, pristine):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    d = fresh_copy(pristine, tmp_path, "one")
    sites = kind_python.strength_sites(d)
    pkg_before = (d / "pkg" / "__init__.py").read_bytes()

    kind_python.apply_site(d, sites[11])

    expected = (
        '"""Calculator: a < b and True are prose here."""\n\ndef check(a, b, xs):\n'
        "    flags = [a == b, a != b, a < b, a >= b, a > b, a <= b]\n"
        "    flags += [a is None, a is not None, a in xs, a not in xs]\n"
        "    return (flags, 0 < a < 10)\n\ndef combine(a, b):\n\n"
        "    def inner(x):\n        return x * 2 / 4\n"
        "    return ((a and b) and inner(a + b - 1) // 3 % 2, True, False)"
    )
    assert (d / "calc.py").read_text(encoding="utf-8") == expected
    assert (d / "pkg" / "__init__.py").read_bytes() == pkg_before


def test_ac_kpy_010_apply_site_index_20_and_mismatches(monkeypatch, tmp_path, pristine):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    d = fresh_copy(pristine, tmp_path, "two")
    sites = kind_python.strength_sites(d)
    calc_before = (d / "calc.py").read_bytes()

    kind_python.apply_site(d, sites[20])

    assert (d / "pkg" / "__init__.py").read_text(encoding="utf-8") == (
        "def sign(n):\n    return -1 if n >= 0 else 1"
    )
    assert (d / "calc.py").read_bytes() == calc_before

    first = sites[0]
    assert field(first, "file") == "calc.py"

    with pytest.raises(ValueError):
        kind_python.apply_site(d, dict(first, index=99))
    assert (d / "calc.py").read_bytes() == calc_before

    with pytest.raises(ValueError):
        kind_python.apply_site(d, dict(first, description="calc.py:5: x -> y"))
    assert (d / "calc.py").read_bytes() == calc_before