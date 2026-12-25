# hotdocs-criterion: sha256:824b412f7b66f09c62a01ae23b3ecbd15ca8f99ded152a364d11604bba0d90ae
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
    path.write_text(text, encoding="utf-8")


def test_ac_mut_014_each_run_has_its_own_temporary_folder_removed_after(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [test-team]\n"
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

    log_path = tmp_path / "logs" / "tmpdirs.log"
    log_path.parent.mkdir()
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_file = tests_dir / "test_qux_tmp.py"
    test_file.write_text(
        "import tempfile\n"
        "import qux\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def test_tmp():\n"
        "    d = tempfile.gettempdir()\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(d + '\\n')\n"
        "    for _ in range(5):\n"
        "        tempfile.mkdtemp()\n"
        "    assert qux.a(1) == 2\n",
        encoding="utf-8",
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

        old_tmpdir = os.environ.get("TMPDIR")
        old_jobs = os.environ.get("HOTDOCS_MUTATION_JOBS")
        old_tempdir = tempfile.tempdir
        os.environ["TMPDIR"] = str(home_tmp)
        os.environ["HOTDOCS_MUTATION_JOBS"] = "1"
        tempfile.tempdir = None
        try:
            result = mutation_scorer.score(
                "comp-qux", repo_root, [str(test_file)], environment
            )
        finally:
            if old_tmpdir is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = old_tmpdir
            if old_jobs is None:
                os.environ.pop("HOTDOCS_MUTATION_JOBS", None)
            else:
                os.environ["HOTDOCS_MUTATION_JOBS"] = old_jobs
            tempfile.tempdir = old_tempdir

        assert field(result, "mutation_error") is None
        assert field(result, "mutation_score") == 1.0

        assert log_path.is_file()
        logged = [
            line for line in log_path.read_text(encoding="utf-8").splitlines() if line
        ]
        # At least the baseline and the mutant's run wrote a line.
        assert len(logged) >= 2, logged

        home_resolved = home_tmp.resolve()
        for d in logged:
            assert Path(d).resolve() != home_resolved, d

        resolved = [str(Path(d).resolve()) for d in logged]
        assert len(set(resolved)) == len(resolved), logged

        for d in logged:
            assert not os.path.exists(d), d

        assert list(home_tmp.iterdir()) == []
    finally:
        environment.close()