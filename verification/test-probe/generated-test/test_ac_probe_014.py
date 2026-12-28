# hotdocs-criterion: sha256:e1124d5dbcd94773833ef5856db0fb036270d86ba533a276b0a2ca6275d3a176
import os
import sys
from pathlib import Path

import test_probe


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _make_stand_in_sandbox_exec(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "sandbox-exec"
    source = (
        "#!/bin/sh\n"
        + 'here="$(cd "$(dirname "$0")" && pwd -P)"\n'
        + "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$here/sandbox-exec.log\"\n"
        + 'last=""\n'
        + 'for a in "$@"; do last="$a"; done\n'
        + 'if [ "$last" = "/usr/bin/true" ]; then\n'
        + "    exit 0\n"
        + "fi\n"
        + "shift 2\n"
        + 'exec "$@"\n'
    )
    script.write_text(source)
    script.chmod(0o755)
    return bin_dir


def test_contained_stub_run_starts_under_sandbox_exec(tmp_path, monkeypatch):
    bin_dir = _make_stand_in_sandbox_exec(tmp_path)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    test_source = (
        "import qux\n"
        "\n"
        "\n"
        "def test_f():\n"
        "    assert qux.f() == 1\n"
    )
    bundle = {"dependency_interfaces": {}, "fixtures": {}}

    report = test_probe.probe(test_source, bundle, "qux", timeout=120.0)

    log = bin_dir / "sandbox-exec.log"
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


def test_not_contained_literal_signal_gives_unsafe_signal(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + str(Path(sys.executable).parent)
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    test_source = (
        "import os\n"
        "import qux\n"
        "def test_x():\n"
        "    assert qux.f() == 2 and False\n"
        "    os.kill(-1, 9)\n"
    )
    bundle = {"dependency_interfaces": {}, "fixtures": {}}

    report = test_probe.probe(test_source, bundle, "qux", timeout=120.0)

    assert field(report, "ok") is False
    findings = field(report, "findings")
    unsafe = [f for f in findings if field(f, "kind") == "unsafe_signal"]
    assert len(unsafe) == 1, repr(findings)
    finding = unsafe[0]
    assert field(finding, "line") == 5
    assert field(finding, "severity") == "error"
    assert str(field(finding, "message")).endswith("signals PID -1"), repr(finding)
    assert field(report, "tests_run") == 0