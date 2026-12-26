# hotdocs-criterion: sha256:a6191989e94faba6aa70b3a362ff60c99f0b8b4f60f5c70107916bb090f448aa
import os
import shlex
import sys
from pathlib import Path

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_stand_in_sandbox_exec(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = bin_dir / "sandbox-exec"
    text = (
        "#!/bin/sh\n"
        + "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> "
        + shlex.quote(str(log))
        + "\n"
        + "for last; do :; done\n"
        + "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        + "  exit 0\n"
        + "fi\n"
        + "shift 2\n"
        + "exec \"$@\"\n"
    )
    script.write_text(text)
    script.chmod(0o755)
    return bin_dir, log


def test_contained_run_goes_through_sandbox_exec(tmp_path, monkeypatch):
    bin_dir, log = make_stand_in_sandbox_exec(tmp_path)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    source = "\n".join([
        "import qux",
        "",
        "",
        "def test_f():",
        "    assert qux.f() == 1",
        "",
    ])
    report = test_probe.probe(source, {"dependency_interfaces": {}}, "qux")

    assert log.is_file(), "stand-in sandbox-exec was never called"
    lines = [line for line in log.read_text().splitlines() if line.strip()]
    run_lines = [
        line for line in lines
        if "pytest" in line and not line.rstrip().endswith("/usr/bin/true")
    ]
    assert run_lines, "no sandbox-exec.log line runs pytest: " + repr(lines)

    findings = field(report, "findings")
    kinds = [field(f, "kind") for f in findings]
    assert "unsafe_signal" not in kinds, repr(findings)


def test_not_contained_literal_signal_is_refused(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + str(Path(sys.executable).parent))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    source = "\n".join([
        "import os",
        "import qux",
        "def test_x():",
        "    assert qux.f() == 2 and False",
        "    os.kill(-1, 9)",
        "",
    ])
    report = test_probe.probe(source, {"dependency_interfaces": {}}, "qux")

    assert field(report, "ok") is False
    findings = field(report, "findings")
    unsafe = [f for f in findings if field(f, "kind") == "unsafe_signal"]
    assert len(unsafe) == 1, repr(findings)
    finding = unsafe[0]
    assert field(finding, "line") == 5
    assert field(finding, "severity") == "error"
    assert field(finding, "message").endswith("signals PID -1"), repr(finding)
    assert field(report, "tests_run") == 0