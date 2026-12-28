# hotdocs-criterion: sha256:1a5763ea6f5196bb534270d3c54c66085da551a7cf9dc6c30dde983405bb2dfe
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


def write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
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
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def a(x):\n    return x + 1\n")


def write_scored_test(tests_dir, log_path):
    tests_dir.mkdir(parents=True)
    test_file = tests_dir / "test_qux_tmp.py"
    source = (
        "import tempfile\n"
        + "\n"
        + "import qux\n"
        + "\n"
        + "LOG = " + repr(str(log_path)) + "\n"
        + "\n"
        + "\n"
        + "def test_a():\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write(tempfile.gettempdir() + " + repr("\n") + ")\n"
        + "    for _ in range(5):\n"
        + "        tempfile.mkdtemp()\n"
        + "    assert qux.a(1) == 2\n"
    )
    test_file.write_text(source)
    return test_file


def test_ac_mut_014(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root)

    log_path = tmp_path / "logs" / "tmpdirs.log"
    log_path.parent.mkdir()
    test_file = write_scored_test(tmp_path / "tests", log_path)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True, field(environment, "failure_message")

    home_tmp = tmp_path / "home_tmp"
    home_tmp.mkdir()

    try:
        saved_tmpdir = os.environ.get("TMPDIR")
        saved_jobs = os.environ.get("HOTDOCS_MUTATION_JOBS")
        saved_contained = os.environ.get("HOTDOCS_CONTAINED")
        saved_tempdir = tempfile.tempdir
        set_contained = False
        try:
            os.environ["TMPDIR"] = str(home_tmp)
            os.environ["HOTDOCS_MUTATION_JOBS"] = "1"
            tempfile.tempdir = None
            # The scored test logs to a file outside the sandbox; on macOS a
            # sandbox-exec mutation profile would deny that write, so when
            # nothing already contains this process there, the test stands in
            # as the containing caller.
            if sys.platform == "darwin" and saved_contained != "1":
                os.environ["HOTDOCS_CONTAINED"] = "1"
                set_contained = True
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
            if set_contained:
                if saved_contained is None:
                    os.environ.pop("HOTDOCS_CONTAINED", None)
                else:
                    os.environ["HOTDOCS_CONTAINED"] = saved_contained
            tempfile.tempdir = saved_tempdir
    finally:
        environment.close()

    assert field(result, "mutation_score") == 1.0, (
        "mutation_score " + repr(field(result, "mutation_score"))
        + ", mutation_error " + repr(field(result, "mutation_error"))
        + ", faulty_output " + repr(field(result, "faulty_output"))
    )

    assert log_path.is_file(), "the scored test never wrote its log"
    logged = [line for line in log_path.read_text().splitlines() if line.strip()]
    assert len(logged) >= 2, repr(logged)

    home_resolved = home_tmp.resolve()
    for entry in logged:
        assert entry != str(home_tmp), repr(entry)
        assert Path(entry).resolve() != home_resolved, repr(entry)

    assert len(set(logged)) == len(logged), repr(logged)
    resolved = [str(Path(entry).resolve()) for entry in logged]
    assert len(set(resolved)) == len(resolved), repr(resolved)

    for entry in logged:
        assert not os.path.exists(entry), repr(entry) + " still exists"

    leftover = sorted(p.name for p in home_tmp.iterdir())
    assert leftover == [], repr(leftover)