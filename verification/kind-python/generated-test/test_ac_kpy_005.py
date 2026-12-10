# hotdocs-criterion: sha256:62bca8effcb4f0b321bb86262e62ecbe4b1c5c97a6ddf1e701874545f2fbf893
import pytest

import kind_python


def _make_calc(tmp_path):
    code_dir = tmp_path / "calc"
    code_dir.mkdir(parents=True, exist_ok=True)
    text = (
        "def boom(m):\n    raise ValueError('bad: ' + m)\n\n\n"
        "def unjson():\n    return {1, 2}\n\n\n"
        "NOTFN = 3\n"
    )
    (code_dir / "calc.py").write_text(text, encoding="utf-8")
    return code_dir


def test_ac_kpy_005_failing_entries_raise_asset_error(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    code_dir = _make_calc(tmp_path)
    run = kind_python.asset_runner(code_dir)

    with pytest.raises(kind_python.AssetError) as excinfo:
        run("boom", ["x"])
    assert str(excinfo.value) == "bad: x"

    with pytest.raises(kind_python.AssetError) as excinfo:
        run("unjson", [])
    assert str(excinfo.value) == "Object of type set is not JSON serializable"

    with pytest.raises(kind_python.AssetError) as excinfo:
        run("missing", [])
    assert str(excinfo.value) == "no entry missing"

    with pytest.raises(kind_python.AssetError) as excinfo:
        run("NOTFN", [])
    assert str(excinfo.value) == "no entry NOTFN"