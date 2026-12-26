# hotdocs-criterion: sha256:bf84c09fca7bf0ab8c57ac20f387a4c5a6580d86c68dc7309e3c7a2771ae24fa
"""AC-RUNENV-011: unsafe_signals and signalling_lines read each file's
syntax tree only; nothing written here is ever run."""

import run_environment


def write_lines(path, lines):
    path.write_text("\n".join(lines) + "\n")
    return path


def test_unsafe_signals_finds_literal_and_negated_pids(tmp_path):
    a = write_lines(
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
    b = write_lines(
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
    broken = write_lines(
        tmp_path / "broken.py",
        [
            "import os",
            "def (:",
            "os.kill(-1, 9)",
        ],
    )
    notes = write_lines(tmp_path / "notes.txt", ["os.kill(-1, 9)"])

    result = run_environment.unsafe_signals([broken, notes])

    assert result == []


def test_signalling_lines_covers_each_signalling_function(tmp_path):
    m = write_lines(
        tmp_path / "m.py",
        [
            "import os",                          # 1
            "import subprocess",                  # 2
            "def stop(p):",                       # 3
            "    os.kill(p, 9)",                  # 4
            "def tidy(ps):",                      # 5
            "    for p in ps:",                   # 6
            "        stop(p)",                    # 7
            "def pk():",                          # 8
            "    subprocess.run(['pkill', 'x'])", # 9
            "def quit(pr):",                      # 10
            "    pr.terminate()",                 # 11
            "def plain(x):",                      # 12
            "    return x + 1",                   # 13
        ],
    )

    result = run_environment.signalling_lines(m)

    assert set(result) == {3, 4, 5, 6, 7, 8, 9, 10, 11}