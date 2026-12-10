# hotdocs-criterion: sha256:05222d64409bd4547762b0bfffdb7376f8c58452d5ea378f1feeb45217c32324
import kind_python


def test_ac_kpy_002_layout_errors_reports_each_unparsable_python_file(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    d = tmp_path / "lay"
    d.mkdir()

    def write_text(rel, text):
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def write_bytes(rel, data):
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    write_text("a.py", "def ok():\n    return 1\n")
    write_text("b.py", "def f(:\n    pass\n")
    write_text("b/c.py", "x = 1\nif x\n    y = 2\n")
    write_bytes("n.py", b"x = 1\x00\n")
    write_bytes("u.py", b"x = '\xff'\n")
    write_text("__pycache__/bad.py", "def (\n")
    write_text("notes.txt", "def (\n")

    result = kind_python.layout_errors(d)

    assert isinstance(result, list)
    assert len(result) == 4, result
    assert result[0] == "b.py:1: SyntaxError: invalid syntax"
    assert result[1] == "b/c.py:2: SyntaxError: expected ':'"
    assert result[2].startswith("n.py:0: SyntaxError: "), result[2]
    assert result[3].startswith("u.py:1: SyntaxError: "), result[3]

    for rel in ("b.py", "b/c.py", "n.py", "u.py"):
        (d / rel).unlink()

    assert kind_python.layout_errors(d) == []