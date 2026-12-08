# hotdocs-criterion: sha256:4f8d0f9ab363a9066b9d666e8e80d4cde15813d4ce59f008ef192cb1d76ebdac
import ast
from pathlib import Path

import kind_sql


FORBIDDEN = {"duckdb", "socket", "http", "urllib", "multiprocessing"}


def _imported_names(tree):
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.append(node.module)
    return names


def test_ac_ksql_001_constants_error_and_imports():
    assert kind_sql.KIND == "sql"
    assert kind_sql.GATE_VERSION == "kind-sql@1.0.0"
    assert kind_sql.TIMEOUT_SECONDS == 30
    assert isinstance(kind_sql.TIMEOUT_SECONDS, int)

    assert isinstance(kind_sql.AssetError, type)
    assert issubclass(kind_sql.AssetError, Exception)
    assert str(kind_sql.AssetError("x")) == "x"

    source = Path(kind_sql.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    names = _imported_names(tree)
    for name in names:
        top = name.split(".", 1)[0]
        assert top not in FORBIDDEN, "forbidden import: " + repr(name)
        assert not top.startswith("hotdocs"), "forbidden import: " + repr(name)