# hotdocs-criterion: sha256:fb5643f800ae49d182a32f4c0d3f017601e6e127dcbb974be8dddf7fc76c10c9
import os
import shlex
import stat
import sys
from pathlib import Path

import run_environment


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_tool(bin_dir, tool, exit_code=0, text=None):
    bin_dir.mkdir(parents=True, exist_ok=True)
    log = bin_dir / (tool + ".log")
    script = "#!/bin/sh\n"
    script += 'echo "$*" >> ' + shlex.quote(str(log)) + "\n"
    if text is not None:
        script += "echo " + shlex.quote(text) + " >&2\n"
    script += "exit " + str(int(exit_code)) + "\n"
    path = bin_dir / tool
    path.write_text(script)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return log


def set_env(monkeypatch, bin_dir, platform, contained=None):
    monkeypatch.setenv("PATH", str(bin_dir))
    if contained is None:
        monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    else:
        monkeypatch.setenv("HOTDOCS_CONTAINED", contained)
    monkeypatch.setattr(sys, "platform", platform)


def test_contained_by_caller(tmp_path, monkeypatch, capsys):
    bin_dir = tmp_path / "bin"
    log = make_tool(bin_dir, "sandbox-exec", exit_code=0)
    set_env(monkeypatch, bin_dir, "darwin", contained="1")

    c = run_environment.containment()

    assert field(c, "contained") is True
    assert field(c, "tool") is None
    assert field(c, "note") == "contained by the caller"
    assert getattr(c, "prefix")() == []
    assert not log.exists()
    err = capsys.readouterr().err
    assert "hotdocs: warning" not in err


def test_contained_by_sandbox_exec(tmp_path, monkeypatch, capsys):
    bin_dir = tmp_path / "bin"
    log = make_tool(bin_dir, "sandbox-exec", exit_code=0)
    set_env(monkeypatch, bin_dir, "darwin")

    c = run_environment.containment()

    assert field(c, "contained") is True
    assert field(c, "tool") == "sandbox-exec"
    assert field(c, "note") == "contained by sandbox-exec"
    assert log.exists()
    lines = [line for line in log.read_text().splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0].rstrip().endswith("/usr/bin/true")
    err = capsys.readouterr().err
    assert "hotdocs: warning" not in err


def test_unshare_refused_bwrap_contains(tmp_path, monkeypatch, capsys):
    bin_dir = tmp_path / "bin"
    make_tool(
        bin_dir,
        "unshare",
        exit_code=1,
        text="unshare: write failed /proc/self/uid_map: Operation not permitted",
    )
    make_tool(bin_dir, "bwrap", exit_code=0)
    set_env(monkeypatch, bin_dir, "linux")

    c = run_environment.containment()

    assert field(c, "contained") is True
    assert field(c, "tool") == "bwrap"
    assert field(c, "note") == "contained by bwrap"
    err = capsys.readouterr().err
    assert "hotdocs: warning" not in err


def test_unshare_refused_no_bwrap(tmp_path, monkeypatch, capsys):
    bin_dir = tmp_path / "bin"
    make_tool(bin_dir, "unshare", exit_code=1, text="unshare: Operation not permitted")
    set_env(monkeypatch, bin_dir, "linux")
    capsys.readouterr()

    c = run_environment.containment()

    expected_note = (
        "not contained: unshare refused: unshare: Operation not permitted; "
        "bwrap not found; installing bubblewrap (bwrap) may allow containment"
    )
    assert field(c, "contained") is False
    assert field(c, "tool") is None
    assert field(c, "note") == expected_note
    err = capsys.readouterr().err
    expected_line = "hotdocs: warning: test runs are " + expected_note
    lines = err.splitlines()
    assert lines.count(expected_line) == 1
    assert sum(1 for line in lines if "hotdocs: warning" in line) == 1


def test_no_tools_darwin(tmp_path, monkeypatch, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    set_env(monkeypatch, empty, "darwin")

    c = run_environment.containment()

    assert field(c, "contained") is False
    assert field(c, "note") == "not contained: sandbox-exec not found"