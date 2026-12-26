# hotdocs-criterion: sha256:ee8988aa49dbff369cc48db25d62ce9fed03fa3f8d98adb1102fd3e0ad881e63
import os
import shlex
import stat
import sys
from pathlib import Path

import run_environment


SIGNALS = (
    "(version 1)(allow default)(deny signal)"
    "(allow signal (target same-sandbox))"
    '(allow process-exec (with no-sandbox) (literal "/bin/ps"))'
)


def make_tool(bin_dir, tool, exit_code, text=""):
    path = bin_dir / tool
    log = bin_dir / (tool + ".log")
    lines = ["#!/bin/sh", 'echo "$*" >> ' + shlex.quote(str(log))]
    if text:
        lines.append("echo " + shlex.quote(text))
    lines.append("exit " + str(exit_code))
    path.write_text("\n".join(lines) + "\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def make_bin(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    return bin_dir


def set_env(monkeypatch, bin_dir, platform):
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", platform)


def test_sandbox_exec_prefix_and_writable_profile(tmp_path, monkeypatch):
    bin_dir = make_bin(tmp_path)
    make_tool(bin_dir, "sandbox-exec", 0)
    job = tmp_path / "job"
    job.mkdir()
    set_env(monkeypatch, bin_dir, "darwin")

    c = run_environment.containment()
    tool_path = str(bin_dir / "sandbox-exec")

    assert c.prefix() == [tool_path, "-p", SIGNALS]

    real = os.path.realpath(str(job))
    expected_profile = (
        SIGNALS
        + "(deny file-write*)(allow file-write* (subpath "
        + '"' + real + '"'
        + ') (literal "/dev/null") (literal "/dev/tty") '
        + '(literal "/dev/dtracehelper") (regex #"^/dev/fd/") '
        + '(regex #"^/dev/ttys"))'
    )
    got = c.prefix(writable=job)
    assert got == [tool_path, "-p", expected_profile]
    assert len(got) == 3
    assert "\n" not in got[2] and "\r" not in got[2]


def test_unshare_prefix_ignores_writable(tmp_path, monkeypatch):
    bin_dir = make_bin(tmp_path)
    make_tool(bin_dir, "unshare", 0)
    job = tmp_path / "job"
    job.mkdir()
    set_env(monkeypatch, bin_dir, "linux")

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
    bin_dir = make_bin(tmp_path)
    make_tool(bin_dir, "unshare", 1, "unshare: operation not permitted")
    make_tool(bin_dir, "bwrap", 0)
    set_env(monkeypatch, bin_dir, "linux")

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