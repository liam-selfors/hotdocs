# hotdocs-criterion: sha256:3211238e7ab2eca8f5767ae40a194d760de1e933372f0522f954f3e9f943679b
import run_environment


def write(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_unsafe_signals_finds_literal_pid_signals_in_order(tmp_path):
    a = write(
        tmp_path / "a.py",
        [
            "import os",
            "from os import kill as k",
            "import signal",
            "os.kill(-1, 9)",
            "k(0, signal.SIGKILL)",
            "os.killpg(-pgid, 9)",
        ],
    )
    b = write(
        tmp_path / "b.py",
        [
            "import os",
            "os.kill(pid, 9)",
            "os.kill(os.getpid(), 9)",
        ],
    )

    result = run_environment.unsafe_signals([a, b])

    assert result == [
        str(a) + ":4: signals PID -1",
        str(a) + ":5: signals PID 0",
        str(a) + ":6: signals PID -pgid",
    ]


def test_unsafe_signals_ignores_unparseable_and_non_python_files(tmp_path):
    bad = write(
        tmp_path / "bad.py",
        [
            "import os",
            "os.kill(-1, 9)",
            "def broken(:",
        ],
    )
    notes = write(tmp_path / "notes.txt", ["os.kill(-1, 9)"])

    result = run_environment.unsafe_signals([bad, notes])

    assert result == []


def test_signalling_lines_covers_every_signalling_function(tmp_path):
    m = write(
        tmp_path / "m.py",
        [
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
        ],
    )

    result = run_environment.signalling_lines(m)

    assert set(result) == {3, 4, 5, 6, 7, 8, 9, 10, 11}