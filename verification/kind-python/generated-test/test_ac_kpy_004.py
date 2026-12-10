# hotdocs-criterion: sha256:e81552e8c364f44e7e3b5308df2014f3e38a0f078f82c5c37a87a07a02148b96
import pytest

import kind_python


CALC_SOURCE = (
    "def add(a, b):\n    return a + b\n\n\n"
    "def nothing():\n    pass\n\n\n"
    "def pair(x):\n    print('noise', end='')\n    return [x, {'k': None}, True]\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_ac_kpy_004(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    code_dir = tmp_path / "calc"
    _write(code_dir / "calc.py", CALC_SOURCE)

    run = kind_python.asset_runner(code_dir)
    assert callable(run)

    assert run("add", [1, 2]) == 3
    assert run("add", ["a", "b"]) == "ab"
    assert run("nothing", []) is None
    assert run("pair", [5]) == [5, {"k": None}, True]

    _write(code_dir / "calc.py", "def add(a, b):\n    return 'new'\n")
    assert run("add", [1, 2]) == "new"

    missing = tmp_path / "nope"
    monkeypatch.setenv("HOTDOCS_PYTHON", str(missing))

    with pytest.raises(kind_python.AssetError) as excinfo:
        run("add", [1, 2])
    assert str(excinfo.value) == "cannot start " + str(missing)

    assert kind_python.surface(code_dir) == {"names": []}