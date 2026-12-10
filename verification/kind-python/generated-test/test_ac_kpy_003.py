# hotdocs-criterion: sha256:5e183948f57f51c1ea40d48973762c0947ca36263c4cbf5a1444a708822b8fbf
import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_ac_kpy_003(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    write(
        tmp_path / "my-mod" / "my_mod.py",
        "import os\nfrom json import dumps\n\nALPHA = 1\n_hidden = 2\n\n\n"
        "def beta():\n    return 3\n\n\nclass Gamma:\n    pass\n",
    )
    result = kind_python.surface(tmp_path / "my-mod")
    assert result == {"names": ["ALPHA", "Gamma", "beta", "dumps", "os"]}

    write(tmp_path / "pk" / "pk" / "__init__.py", "from .sub import val\n")
    write(tmp_path / "pk" / "pk" / "sub.py", "val = 1\n")
    result = kind_python.surface(tmp_path / "pk")
    assert result == {"names": ["sub", "val"]}

    write(tmp_path / "bad" / "bad.py", "raise RuntimeError('no')\n")
    result = kind_python.surface(tmp_path / "bad")
    assert result == {"names": []}