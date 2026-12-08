# hotdocs-criterion: sha256:206b5655664c38413144166bec77eb1d82f58222c075f2705f16aeb2dd2b6fe9
import ast
from pathlib import Path

import kind_container_policy


FORBIDDEN_TOP = {"socket", "http", "urllib", "requests"}


def _imported_module_names(tree):
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module is not None:
                names.append(node.module)
    return names


def test_ac_kcp_001_constants_exception_and_imports():
    source = Path(kind_container_policy.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)

    assert kind_container_policy.KIND == "container-policy"
    assert kind_container_policy.GATE_VERSION == "kind-container-policy@1.0.0"
    assert kind_container_policy.CONTAINER_ENGINES == ("podman", "docker")
    assert kind_container_policy.PROBE_IMAGE == "docker.io/library/python:3.13-slim"
    assert kind_container_policy.TIMEOUT_SECONDS == 30

    assert isinstance(kind_container_policy.AssetError, type)
    assert issubclass(kind_container_policy.AssetError, Exception)
    assert str(kind_container_policy.AssetError("x")) == "x"

    offending = []
    for name in _imported_module_names(tree):
        top = name.split(".", 1)[0]
        if top in FORBIDDEN_TOP or top.startswith("hotdocs"):
            offending.append(name)
    assert offending == []