# hotdocs-criterion: sha256:6adeb57efc9fc8ea7d73434e3166a006d8d4a558882da4e8727620caa1fb9023
import pytest

import kind_python


CALC_SOURCE = (
    "def boom(m):\n    raise ValueError('bad: ' + m)\n\n\n"
    "def unjson():\n    return {1, 2}\n\n\n"
    "NOTFN = 3\n"
)


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    code_dir = tmp_path / "calc"
    code_dir.mkdir(parents=True, exist_ok=True)
    (code_dir / "calc.py").write_text(CALC_SOURCE, encoding="utf-8")
    return kind_python.asset_runner(code_dir)


def test_raising_entry_gives_its_message(run):
    with pytest.raises(kind_python.AssetError) as excinfo:
        run("boom", ["x"])
    assert str(excinfo.value) == "bad: x"


def test_unserializable_result_gives_json_error(run):
    with pytest.raises(kind_python.AssetError) as excinfo:
        run("unjson", [])
    assert str(excinfo.value) == "Object of type set is not JSON serializable"


def test_missing_entry(run):
    with pytest.raises(kind_python.AssetError) as excinfo:
        run("missing", [])
    assert str(excinfo.value) == "no entry missing"


def test_non_callable_entry(run):
    with pytest.raises(kind_python.AssetError) as excinfo:
        run("NOTFN", [])
    assert str(excinfo.value) == "no entry NOTFN"