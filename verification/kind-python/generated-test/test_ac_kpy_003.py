# hotdocs-criterion: sha256:7805bfffcf68315ba97c851ced267b50443f897339a3626e00888909a2e4452d
import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_ac_kpy_003_flat_module_surface(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    code_dir = tmp_path / "my-mod"
    _write(
        code_dir / "my_mod.py",
        "import os\nfrom json import dumps\n\nALPHA = 1\n_hidden = 2\n\n\ndef beta():\n    return 3\n\n\nclass Gamma:\n    pass\n",
    )
    result = kind_python.surface(code_dir)
    assert result == {"names": ["ALPHA", "Gamma", "beta", "dumps", "os"]}


def test_ac_kpy_003_package_surface(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    code_dir = tmp_path / "pk"
    _write(code_dir / "pk" / "__init__.py", "from .sub import val\n")
    _write(code_dir / "pk" / "sub.py", "val = 1\n")
    result = kind_python.surface(code_dir)
    assert result == {"names": ["sub", "val"]}


def test_ac_kpy_003_failing_import_gives_empty_names(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)
    code_dir = tmp_path / "bad"
    _write(code_dir / "bad.py", "raise RuntimeError('no')\n")
    result = kind_python.surface(code_dir)
    assert result == {"names": []}