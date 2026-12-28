# hotdocs-criterion: sha256:112256066c941f5c87401734b57d65b588cdd57f4d9adad1fd57be68602bac5c
import os
import stat
import sys

import run_environment


SIGNALS = (
    '(version 1)(allow default)(deny signal)'
    '(allow signal (target same-sandbox))'
    '(allow process-exec (with no-sandbox) (literal "/bin/ps"))'
)


def make_tool(bin_dir, name, exit_code):
    path = bin_dir / name
    source = (
        "#!/bin/sh\n"
        + 'echo "$*" >> "$0.log"\n'
        + "exit " + str(int(exit_code)) + "\n"
    )
    path.write_text(source)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def setup_env(monkeypatch, bin_dir, platform):
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", platform)


def test_sandbox_exec_prefix_and_writable_profile(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make_tool(bin_dir, "sandbox-exec", 0)
    job = tmp_path / "job"
    job.mkdir()
    setup_env(monkeypatch, bin_dir, "darwin")

    c = run_environment.containment()
    tool_path = str(bin_dir / "sandbox-exec")

    assert c.prefix() == [tool_path, "-p", SIGNALS]

    real = os.path.realpath(job)
    writes = (
        '(deny file-write*)(allow file-write* (subpath "'
        + real
        + '") (literal "/dev/null") (literal "/dev/tty") '
        + '(literal "/dev/dtracehelper") (regex #"^/dev/fd/") '
        + '(regex #"^/dev/ttys"))'
    )
    got = c.prefix(writable=job)
    assert got == [tool_path, "-p", SIGNALS + writes]
    assert len(got) == 3
    assert "\n" not in got[1]
    assert "\r" not in got[1]


def test_unshare_prefix_ignores_writable(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make_tool(bin_dir, "unshare", 0)
    job = tmp_path / "job"
    job.mkdir()
    setup_env(monkeypatch, bin_dir, "linux")

    c = run_environment.containment()
    expected = [
        str(bin_dir / "unshare"),
        "--user",
        "--map-current-user",
        "--pid",
        "--fork",
        "--mount",
        "--mount-proc",
    ]
    assert c.prefix() == expected
    assert c.prefix(writable=job) == expected


def test_bwrap_prefix_when_unshare_refuses(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    make_tool(bin_dir, "unshare", 1)
    make_tool(bin_dir, "bwrap", 0)
    setup_env(monkeypatch, bin_dir, "linux")

    c = run_environment.containment()
    assert c.prefix() == [
        str(bin_dir / "bwrap"),
        "--unshare-pid",
        "--die-with-parent",
        "--dev-bind",
        "/",
        "/",
        "--proc",
        "/proc",
    ]