# hotdocs-criterion: sha256:81980d170de2b8fbb14d4e5e4fc72e7297cbda291c43b5d2ec7afd1dd7ad148f
import importlib.util
import os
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
    _write(
        repo_root / "gen" / "qux" / "qux.py",
        "def a(x):\n    return x + 1\n",
    )

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    log_path = tmp_path / "logged_tmpdirs.txt"
    test_file = tests_dir / "test_qux_tmp.py"
    _write(
        test_file,
        "import tempfile\n"
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def test_a():\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(tempfile.gettempdir() + '\\n')\n"
        "    for _ in range(5):\n"
        "        tempfile.mkdtemp()\n"
        "    assert qux.a(1) == 2\n",
    )

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True

        home_tmp = tmp_path / "home_tmp"
        home_tmp.mkdir()
        assert not home_tmp.resolve().is_relative_to(repo_root.resolve())

        saved_tmpdir = os.environ.get("TMPDIR")
        saved_jobs = os.environ.get("HOTDOCS_MUTATION_JOBS")
        saved_tempdir = tempfile.tempdir
        os.environ["TMPDIR"] = str(home_tmp)
        os.environ["HOTDOCS_MUTATION_JOBS"] = "1"
        tempfile.tempdir = None
        try:
            result = mutation_scorer.score(
                "comp-qux", repo_root, [str(test_file)], environment
            )
        finally:
            if saved_tmpdir is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = saved_tmpdir
            if saved_jobs is None:
                os.environ.pop("HOTDOCS_MUTATION_JOBS", None)
            else:
                os.environ["HOTDOCS_MUTATION_JOBS"] = saved_jobs
            tempfile.tempdir = saved_tempdir

        assert field(result, "mutation_error") is None, field(result, "mutation_error")
        assert field(result, "mutation_score") == 1.0

        assert log_path.is_file()
        logged = [line for line in log_path.read_text().splitlines() if line.strip()]
        # At least the baseline and the mutant's run each logged their folder.
        assert len(logged) >= 2, logged

        home_real = os.path.realpath(str(home_tmp))
        for d in logged:
            assert d != str(home_tmp)
            assert os.path.realpath(d) != home_real

        real_logged = [os.path.realpath(d) for d in logged]
        assert len(set(logged)) == len(logged), logged
        assert len(set(real_logged)) == len(real_logged), logged

        for d in logged:
            assert not os.path.exists(d), d

        assert list(home_tmp.iterdir()) == []
    finally:
        environment.close()