# hotdocs-criterion: sha256:b06b4f2f7ecbbfddc48854624dc7615208fde256a89821d8b2d3ca66ed95c46e
"""AC-ASSEMBLE-014: the assembler reads corpus structure only through
spec-linter's load_corpus, and imports no YAML or Markdown parser."""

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
    return files


def _parsed():
    result = []
    for path in _module_files():
        source = path.read_text(encoding="utf-8")
        result.append((path, ast.parse(source, filename=str(path))))
    return result


def _top(name):
    return (name or "").split(".")[0]


def test_ac_assemble_014_no_parser_imports_and_uses_load_corpus():
    parsed = _parsed()
    assert parsed, "no .py files found for the module under test"

    offending = []
    load_corpus_calls = 0
    for path, tree in parsed:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if _top(alias.name) in FORBIDDEN:
                        offending.append((str(path), node.lineno, alias.name))
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and _top(node.module) in FORBIDDEN:
                    offending.append((str(path), node.lineno, node.module))
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Attribute) and func.attr == "load_corpus":
                    load_corpus_calls += 1

    assert offending == [], (
        "the module imports a forbidden parser library: " + repr(offending)
    )
    assert load_corpus_calls >= 1, (
        "no call whose function is an attribute named load_corpus was found"
    )