# hotdocs-criterion: sha256:4dddbeafa746aeef5988039c8e727745942f9f50d1aa8a2a7dd6483386de2ca6
import ast
from pathlib import Path

import spec_bundle_assembler


FORBIDDEN = {"yaml", "ruamel", "markdown", "mistune", "frontmatter", "commonmark"}


def _module_files():
    module_file = Path(spec_bundle_assembler.__file__).resolve()
    if module_file.name == "__init__.py":
        files = sorted(p for p in module_file.parent.rglob("*.py") if p.is_file())
    else:
        files = [module_file]
    assert files, "no .py files found for the module under test"
    return files


def _top(name):
    return (name or "").split(".")[0]


def _forbidden_imports(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _top(alias.name) in FORBIDDEN:
                    found.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and _top(node.module) in FORBIDDEN:
                found.append(node.module)
    return found


def _has_load_corpus_attribute_call(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "load_corpus":
                return True
    return False


def test_no_parser_dependencies_and_reads_corpus_through_load_corpus():
    files = _module_files()
    offenders = {}
    calls_load_corpus = False
    for path in files:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        bad = _forbidden_imports(tree)
        if bad:
            offenders[str(path)] = bad
        if _has_load_corpus_attribute_call(tree):
            calls_load_corpus = True

    assert offenders == {}, "forbidden third-party imports found: " + repr(offenders)
    assert calls_load_corpus, (
        "no .py file of the module calls an attribute named load_corpus: "
        + repr([str(p) for p in files])
    )