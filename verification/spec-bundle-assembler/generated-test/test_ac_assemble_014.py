# hotdocs-criterion: sha256:7b5d3635cf4a651c070015bb4c580e40c4022db3f27802b8792a7da042d7aaf6
import ast
from pathlib import Path

import spec_bundle_assembler


FORBIDDEN = {"yaml", "ruamel", "markdown", "mistune", "frontmatter", "commonmark"}


def _module_files():
    module_file = Path(spec_bundle_assembler.__file__).resolve()
    if module_file.name == "__init__.py":
        files = sorted(
            p for p in module_file.parent.rglob("*.py")
            if "__pycache__" not in p.parts
        )
    else:
        files = [module_file]
    assert files, "no .py files found for the module under test"
    return files


def _parse(path):
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _forbidden_imports(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top in FORBIDDEN:
                    found.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                top = node.module.split(".")[0]
                if top in FORBIDDEN:
                    found.append(node.module)
    return found


def _has_load_corpus_attribute_call(tree):
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "load_corpus"
        ):
            return True
    return False


def test_ac_assemble_014_no_parser_imports_and_uses_load_corpus():
    files = _module_files()
    trees = {path: _parse(path) for path in files}

    offenders = {}
    for path, tree in trees.items():
        bad = _forbidden_imports(tree)
        if bad:
            offenders[str(path)] = bad
    assert not offenders, (
        "module under test imports a forbidden parser library: " + repr(offenders)
    )

    assert any(_has_load_corpus_attribute_call(tree) for tree in trees.values()), (
        "no .py file of the module under test contains a call whose function "
        "is an attribute named load_corpus"
    )