# hotdocs-criterion: sha256:912b05f51d3f1faba2b2536962bb8394c46e16f760895f9fdceda4a4c5ba0f12
import importlib.util
import sys
import tempfile
import threading
import time
from pathlib import Path

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    component_md = (
        "---\n"
        + "id: comp-qux\n"
        + "title: Qux\n"
        + "status: draft\n"
        + "owners: [qux-team]\n"
        + "sealed: true\n"
        + "source_path: legacy/qux/\n"
        + "---\n"
        + "\n"
        + "# Qux\n"
    )
    (comp_dir / "component.md").write_text(component_md)

    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def n():\n    return 1 + 1\n")


def _test_source():
    return (
        "import time\n"
        + "\n"
        + "import pytest\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "\n"
        + "@pytest.fixture\n"
        + "def ready():\n"
        + "    while qux.n() != 2:\n"
        + "        time.sleep(0.1)\n"
        + "    return True\n"
        + "\n"
        + "\n"
        + "def test_n(ready):\n"
        + "    assert qux.n() >= 0\n"
    )


def test_ac_mut_022(tmp_path, monkeypatch):
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setenv("HOTDOCS_MUTATION_JOBS", "1")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = Path(tempfile.mkdtemp(dir=str(tmp_path)))
    test_file = tests_dir / "test_qux_ready.py"
    test_file.write_text(_test_source())
    assert not str(test_file.resolve()).startswith(str(repo_root.resolve()))

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        outcome = {}

        def target():
            try:
                outcome["result"] = mutation_scorer.score(
                    "comp-qux", repo_root, [str(test_file.resolve())], environment
                )
            except BaseException as exc:  # noqa: BLE001
                outcome["error"] = exc

        started = time.monotonic()
        worker = threading.Thread(target=target, daemon=True)
        worker.start()
        worker.join(timeout=125)
        elapsed = time.monotonic() - started

        assert not worker.is_alive(), "score did not return within 120 seconds"
        if "error" in outcome:
            raise outcome["error"]
        assert elapsed < 120, "score took " + repr(elapsed) + " seconds"

        result = outcome["result"]
        detail = (
            "mutation_error="
            + repr(field(result, "mutation_error"))
            + " faulty_tests="
            + repr(field(result, "faulty_tests"))
        )
        assert field(result, "mutants") == 1, detail
        assert field(result, "killed") == 1, detail
        assert list(field(result, "survivors")) == [], detail
    finally:
        environment.close()