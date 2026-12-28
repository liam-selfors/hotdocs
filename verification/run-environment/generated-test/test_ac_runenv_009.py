# hotdocs-criterion: sha256:db2535079fe4fb9ac19ccffb7e204d2dd9020cf1fb9e6d72a143729346f6b253
import os
import shlex
import stat
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_tool(bin_dir, tool, exit_code=0, message=None):
    log = bin_dir / (tool + ".log")
    source = "#!/bin/sh\n"
    source += "echo \"$*\" >> " + shlex.quote(str(log)) + "\n"
    if message is not None:
        source += "echo " + shlex.quote(message) + " >&2\n"
    source += "exit " + str(int(exit_code)) + "\n"
    path = bin_dir / tool
    path.write_text(source)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return log


def make_bin(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    return bin_dir


def warning_lines(err):
    return [line for line in err.splitlines() if line.startswith("hotdocs: warning: test runs are ")]


def test_contained_by_caller(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    log = make_tool(bin_dir, "sandbox-exec", exit_code=0)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setattr(sys, "platform", "darwin")
    capsys.readouterr()

    result = run_environment.containment()
    captured = capsys.readouterr()

    assert field(result, "contained") is True
    assert field(result, "tool") is None
    assert field(result, "note") == "contained by the caller"
    assert result.prefix() == []
    assert not log.exists()
    assert warning_lines(captured.err) == []


def test_contained_by_sandbox_exec(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    log = make_tool(bin_dir, "sandbox-exec", exit_code=0)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    capsys.readouterr()

    result = run_environment.containment()
    captured = capsys.readouterr()

    assert field(result, "contained") is True
    assert field(result, "tool") == "sandbox-exec"
    assert field(result, "note") == "contained by sandbox-exec"
    assert log.exists()
    lines = [line for line in log.read_text().splitlines() if line != ""]
    assert len(lines) == 1
    assert lines[0].rstrip().endswith("/usr/bin/true")
    assert warning_lines(captured.err) == []


def test_unshare_refused_bwrap_contains(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    make_tool(
        bin_dir,
        "unshare",
        exit_code=1,
        message="unshare: write failed /proc/self/uid_map: Operation not permitted",
    )
    make_tool(bin_dir, "bwrap", exit_code=0)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    capsys.readouterr()

    result = run_environment.containment()
    captured = capsys.readouterr()

    assert field(result, "contained") is True
    assert field(result, "tool") == "bwrap"
    assert field(result, "note") == "contained by bwrap"
    assert warning_lines(captured.err) == []


def test_linux_not_contained_warns_once(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    make_tool(bin_dir, "unshare", exit_code=1, message="unshare: Operation not permitted")
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    capsys.readouterr()

    result = run_environment.containment()
    captured = capsys.readouterr()

    expected_note = (
        "not contained: unshare refused: unshare: Operation not permitted; "
        "bwrap not found; installing bubblewrap (bwrap) may allow containment"
    )
    assert field(result, "contained") is False
    assert field(result, "tool") is None
    assert field(result, "note") == expected_note
    expected_line = "hotdocs: warning: test runs are " + expected_note
    assert captured.err.splitlines().count(expected_line) == 1
    assert warning_lines(captured.err) == [expected_line]


def test_darwin_no_tools(tmp_path, monkeypatch, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    capsys.readouterr()

    result = run_environment.containment()
    captured = capsys.readouterr()

    assert field(result, "contained") is False
    assert field(result, "note") == "not contained: sandbox-exec not found"
    expected_line = "hotdocs: warning: test runs are not contained: sandbox-exec not found"
    assert warning_lines(captured.err) == [expected_line]