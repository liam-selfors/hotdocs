# hotdocs-criterion: sha256:ef5b196c3b531ccdae264828c936ab9bace17e8de2b2b4c2013bea0403f0e56d
import run_environment


def write(path, lines):
    path.write_text("\n".join(lines) + "\n")
    return path


def test_unsafe_signals_finds_literal_pid_signals(tmp_path):
    a = write(tmp_path / "a.py", [
        "import os",
        "from os import kill as k",
        "import signal",
        "os.kill(-1, 9)",
        "k(0, signal.SIGKILL)",
        "os.killpg(-pgid, 9)",
    ])
    b = write(tmp_path / "b.py", [
        "import os",
        "os.kill(pid, 9)",
        "os.kill(os.getpid(), 9)",
    ])
    result = run_environment.unsafe_signals([a, b])
    expected = [
        str(a) + ":4: signals PID -1",
        str(a) + ":5: signals PID 0",
        str(a) + ":6: signals PID -pgid",
    ]
    assert result == expected


def test_unsafe_signals_ignores_unparseable_and_non_python(tmp_path):
    broken = write(tmp_path / "broken.py", [
        "import os",
        "def (:",
        "os.kill(-1, 9)",
    ])
    notes = write(tmp_path / "notes.txt", [
        "os.kill(-1, 9)",
    ])
    result = run_environment.unsafe_signals([broken, notes])
    assert result == []


def test_signalling_lines_covers_signalling_functions(tmp_path):
    m = write(tmp_path / "m.py", [
        "import os",
        "import subprocess",
        "def stop(p):",
        "    os.kill(p, 9)",
        "def tidy(ps):",
        "    for p in ps:",
        "        stop(p)",
        "def pk():",
        "    subprocess.run(['pkill', 'x'])",
        "def quit(pr):",
        "    pr.terminate()",
        "def plain(x):",
        "    return x + 1",
    ])
    result = run_environment.signalling_lines(m)
    assert set(result) == {3, 4, 5, 6, 7, 8, 9, 10, 11}
    assert isinstance(result, set)