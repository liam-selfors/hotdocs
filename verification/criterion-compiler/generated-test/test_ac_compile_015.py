# hotdocs-criterion: sha256:6fdea4bd2a019632dca49fcce936dd42eb463c170389af4a5877e5cf1ceea6e9
import importlib
import shutil
import sys
from pathlib import Path

import criterion_compiler


def _source_location():
    original_file = Path(criterion_compiler.__file__).resolve()
    if original_file.name == "__init__.py":
        return original_file.parent, True
    return original_file, False


def test_ac_compile_015_loads_by_path_alone(tmp_path):
    source, is_package = _source_location()

    fresh_dir = tmp_path / "fresh"
    fresh_dir.mkdir()
    if is_package:
        shutil.copytree(
            source,
            fresh_dir / "criterion_compiler",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    else:
        shutil.copy2(source, fresh_dir / "criterion_compiler.py")

    saved_modules = {
        name: mod
        for name, mod in sys.modules.items()
        if name == "criterion_compiler" or name.startswith("criterion_compiler.")
    }
    saved_path = list(sys.path)

    try:
        for name in list(saved_modules):
            del sys.modules[name]
        assert "criterion_compiler" not in sys.modules

        sys.path.insert(0, str(fresh_dir))
        importlib.invalidate_caches()

        module = importlib.import_module("criterion_compiler")

        module_file = Path(module.__file__).resolve()
        fresh_resolved = fresh_dir.resolve()
        assert fresh_resolved in module_file.parents, (
            "module __file__ " + repr(str(module_file))
            + " does not lie in " + repr(str(fresh_resolved))
        )

        assert hasattr(module, "compile")
        assert callable(module.compile)
        assert hasattr(module, "compile_criterion")
        assert callable(module.compile_criterion)
    finally:
        sys.path[:] = saved_path
        for name in [
            n for n in list(sys.modules)
            if n == "criterion_compiler" or n.startswith("criterion_compiler.")
        ]:
            del sys.modules[name]
        sys.modules.update(saved_modules)
        importlib.invalidate_caches()