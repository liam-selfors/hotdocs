# hotdocs-criterion: sha256:35cda64bffd0f7fb25c588ce271b012b0e1189e3decffa675c91b3b972d6c219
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
    text = "#!/bin/sh\n"
    text += "printf '%s\\n' \"$*\" >> " + shlex.quote(str(log)) + "\n"
    if message is not None:
        text += "echo " + shlex.quote(message) + " >&2\n"
    text += "exit " + str(int(exit_code)) + "\n"
    path = bin_dir / tool
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return log


def make_bin(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    return bin_dir


def test_caller_contained_skips_probe(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    log = make_tool(bin_dir, "sandbox-exec", 0)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")
    monkeypatch.setattr(sys, "platform", "darwin")

    c = run_environment.containment()

    assert field(c, "contained") is True
    assert field(c, "tool") is None
    assert field(c, "note") == "contained by the caller"
    assert c.prefix() == []
    assert not log.exists()
    assert capsys.readouterr().err == ""


def test_sandbox_exec_probe_succeeds(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    log = make_tool(bin_dir, "sandbox-exec", 0)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    c = run_environment.containment()

    assert field(c, "contained") is True
    assert field(c, "tool") == "sandbox-exec"
    assert field(c, "note") == "contained by sandbox-exec"
    lines = log.read_text().splitlines()
    assert len(lines) == 1
    assert lines[0].endswith("/usr/bin/true")
    assert capsys.readouterr().err == ""


def test_unshare_refused_bwrap_succeeds(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    make_tool(
        bin_dir,
        "unshare",
        1,
        "unshare: write failed /proc/self/uid_map: Operation not permitted",
    )
    make_tool(bin_dir, "bwrap", 0)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")

    c = run_environment.containment()

    assert field(c, "contained") is True
    assert field(c, "tool") == "bwrap"
    assert field(c, "note") == "contained by bwrap"
    assert "hotdocs: warning" not in capsys.readouterr().err


def test_unshare_refused_no_bwrap_not_contained(tmp_path, monkeypatch, capsys):
    bin_dir = make_bin(tmp_path)
    make_tool(bin_dir, "unshare", 1, "unshare: Operation not permitted")
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "linux")

    c = run_environment.containment()

    expected_note = (
        "not contained: unshare refused: unshare: Operation not permitted; "
        "bwrap not found; installing bubblewrap (bwrap) may allow containment"
    )
    assert field(c, "contained") is False
    assert field(c, "tool") is None
    assert field(c, "note") == expected_note
    err_lines = capsys.readouterr().err.splitlines()
    warning = "hotdocs: warning: test runs are " + expected_note
    assert err_lines.count(warning) == 1


def test_no_tools_darwin_not_contained(tmp_path, monkeypatch):
    bin_dir = make_bin(tmp_path)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    c = run_environment.containment()

    assert field(c, "contained") is False
    assert field(c, "note") == "not contained: sandbox-exec not found"