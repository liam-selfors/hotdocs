# hotdocs-criterion: sha256:68ad715bea382ec9e184452f0cb73f25c1fac5b306974f9106c316605a794508
import importlib.util
import os
import shutil
import sys
import tempfile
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_ac_mut_014(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n",
    )
    _write(repo_root / "gen" / "qux" / "qux.py", "def a(x):\n    return x + 1\n")

    log = tmp_path / "logs" / "tmpdirs.log"
    log.parent.mkdir(parents=True, exist_ok=True)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_tmp.py"
    inner = (
        "import tempfile\n"
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def test_tmp():\n"
        "    with open(LOG, 'a') as handle:\n"
        "        handle.write(tempfile.gettempdir() + '\\n')\n"
        "    for _ in range(5):\n"
        "        tempfile.mkdtemp()\n"
        "    assert qux.a(1) == 2\n"
    )
    test_file.write_text(inner)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    home_tmp = None
    try:
        assert field(environment, "ok") is True

        home_tmp = Path(tempfile.mkdtemp())
        assert not str(home_tmp.resolve()).startswith(str(repo_root.resolve()) + os.sep)

        keys = ("TMPDIR", "HOTDOCS_MUTATION_JOBS", "HOTDOCS_CONTAINED")
        saved_env = {key: os.environ.get(key) for key in keys}
        saved_tempdir = tempfile.tempdir
        try:
            os.environ["TMPDIR"] = str(home_tmp)
            os.environ["HOTDOCS_MUTATION_JOBS"] = "1"
            # Keep runs free to write the log file outside the sandbox: on
            # macOS a sandbox-exec box would deny writes outside the job's <tmp>.
            os.environ["HOTDOCS_CONTAINED"] = "1"
            tempfile.tempdir = None
            result = mutation_scorer.score(
                "comp-qux", repo_root, [str(test_file)], environment
            )
        finally:
            for key, value in saved_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            tempfile.tempdir = saved_tempdir

        assert field(result, "mutation_score") == 1.0

        assert log.is_file()
        logged = [line.strip() for line in log.read_text().splitlines() if line.strip()]
        assert len(logged) >= 2, logged

        home_real = os.path.realpath(str(home_tmp))
        for directory in logged:
            assert os.path.realpath(directory) != home_real, logged

        assert len(set(os.path.realpath(d) for d in logged)) == len(logged), logged

        for directory in logged:
            assert not os.path.exists(directory), directory

        assert os.listdir(str(home_tmp)) == []
    finally:
        environment.close()
        if home_tmp is not None:
            shutil.rmtree(str(home_tmp), ignore_errors=True)