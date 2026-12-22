# hotdocs-criterion: sha256:c3cafa4d22226174a364f02ce20924500bbcd69a89ec44aecd58a653794ea4af
import os
import stat
import sys
from pathlib import Path

import driver_browser


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _is_helper_line(line):
    parts = line.split()
    return len(parts) >= 2 and parts[-1] == "version" and parts[0] != "-m"


def _write_stand_in(repo_root, mode):
    bin_dir = repo_root / ".hotdocs" / "env" / "driver-browser" / "bin"
    bin_dir.mkdir(parents=True)
    python = bin_dir / "python"
    source = (
        "#!" + sys.executable + "\n"
        "import os\n"
        "import sys\n"
        "HERE = os.path.dirname(os.path.abspath(__file__))\n"
        "LOG = os.path.join(HERE, " + repr("calls.txt") + ")\n"
        "MODE = " + repr(mode) + "\n"
        "args = sys.argv[1:]\n"
        "with open(LOG, 'a') as f:\n"
        "    f.write(' '.join(args) + '\\n')\n"
        "def is_helper(parts):\n"
        "    return len(parts) >= 2 and parts[-1] == 'version' and parts[0] != '-m'\n"
        "if args[:3] == ['-m', 'playwright', '--version']:\n"
        "    sys.stdout.write('Version 1.64.1\\n')\n"
        "    sys.exit(0)\n"
        "if args[:4] == ['-m', 'playwright', 'install', 'chromium']:\n"
        "    sys.exit(0)\n"
        "if is_helper(args):\n"
        "    if MODE == 'timeout':\n"
        "        lines = [\n"
        "            " + repr("Traceback (most recent call last):") + ",\n"
        "            " + repr("TimeoutError: BrowserType.launch: Timeout 120000ms exceeded.") + ",\n"
        "            " + repr("{") + ",\n"
        "            " + repr("  code: 'ETIMEDOUT'") + ",\n"
        "            " + repr("}") + ",\n"
        "        ]\n"
        "        sys.stderr.write('\\n'.join(lines) + '\\n')\n"
        "        sys.exit(1)\n"
        "    if MODE == 'brace':\n"
        "        sys.stderr.write(" + repr("}") + " + '\\n')\n"
        "        sys.exit(1)\n"
        "    if MODE == 'missing':\n"
        "        with open(LOG) as f:\n"
        "            count = sum(1 for l in f if is_helper(l.split()))\n"
        "        if count <= 1:\n"
        "            sys.exit(3)\n"
        "        sys.stdout.write(" + repr("130.0.6723.31") + " + '\\n')\n"
        "        sys.exit(0)\n"
        "sys.exit(0)\n"
    )
    python.write_text(source)
    python.chmod(python.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir / "calls.txt"


def _calls(calls_path):
    if not calls_path.exists():
        return []
    return calls_path.read_text().splitlines()


def test_failed_launch_reports_last_meaningful_stderr_line_and_never_installs(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    calls_path = _write_stand_in(repo_root, "timeout")

    report = driver_browser.provision(repo_root)

    assert field(report, "ok") is False
    assert field(report, "versions") == {}
    assert field(report, "lockfile_sha256") is None
    assert field(report, "reason") == (
        "browser environment: launching chromium failed: code: 'ETIMEDOUT'"
    )
    lines = _calls(calls_path)
    assert not any("install chromium" in line for line in lines)


def test_failed_launch_with_no_meaningful_stderr_reports_exit_code(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    calls_path = _write_stand_in(repo_root, "brace")

    report = driver_browser.provision(repo_root)

    assert field(report, "ok") is False
    assert field(report, "reason") == (
        "browser environment: launching chromium failed: exit code 1"
    )
    assert not any("install chromium" in line for line in _calls(calls_path))


def test_missing_chromium_is_installed_once_then_checked_again(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    calls_path = _write_stand_in(repo_root, "missing")

    report = driver_browser.provision(repo_root)

    assert field(report, "ok") is True, field(report, "reason")
    assert field(report, "versions") == {
        "playwright": "1.64.1",
        "chromium": "130.0.6723.31",
    }
    lines = _calls(calls_path)
    install_indexes = [i for i, line in enumerate(lines) if "install chromium" in line]
    assert len(install_indexes) == 1
    helper_indexes = [i for i, line in enumerate(lines) if _is_helper_line(line)]
    assert helper_indexes, lines
    assert install_indexes[0] > helper_indexes[0]