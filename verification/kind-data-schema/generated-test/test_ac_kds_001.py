# hotdocs-criterion: sha256:c9a1bec7a06c1bca228fac9575e03614ec0dd4af6188e9adc0201a52f668d760
import ast
from pathlib import Path

import kind_data_schema


FORBIDDEN = {"subprocess", "socket", "http", "urllib", "multiprocessing"}


def _imported_names(tree):
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None:
                names.append(node.module)
    return names


def test_ac_kds_001_constants_error_and_imports():
    assert kind_data_schema.KIND == "data-schema"
    assert kind_data_schema.GATE_VERSION == "kind-data-schema@1.0.0"
    assert isinstance(kind_data_schema.AssetError, type)
    assert issubclass(kind_data_schema.AssetError, Exception)

    source = Path(kind_data_schema.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)

    for name in _imported_names(tree):
        head = name.split(".", 1)[0]
        assert head not in FORBIDDEN, "forbidden import: " + repr(name)
        assert not head.startswith("hotdocs"), "forbidden import: " + repr(name)