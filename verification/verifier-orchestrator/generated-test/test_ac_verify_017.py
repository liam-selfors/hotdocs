# hotdocs-criterion: sha256:167db8d695d40ee6f06453808cafab16c7185492f6117223a4b44f4e4d6aab0f
import importlib
import subprocess
import sys
from pathlib import Path

import verifier_orchestrator


def test_gate_version_equals_documented_value():
    # Read the module-level constant directly, without calling verify.
    value = verifier_orchestrator.GATE_VERSION
    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"


def test_gate_version_readable_while_verify_unusable(monkeypatch):
    # Reading GATE_VERSION must not depend on verify ever being called.
    calls = []

    def exploding_verify(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("verify must not be called to read GATE_VERSION")

    monkeypatch.setattr(verifier_orchestrator, "verify", exploding_verify)
    assert verifier_orchestrator.GATE_VERSION == "verifier-orchestrator@5.0.0"
    assert calls == []


def test_gate_version_in_fresh_import():
    # A fresh interpreter that only imports the module and reads the constant.
    module_dir = str(Path(verifier_orchestrator.__file__).resolve().parent)
    code = (
        "import sys\n"
        "sys.path.insert(0, " + repr(module_dir) + ")\n"
        "import verifier_orchestrator\n"
        "sys.stdout.write(verifier_orchestrator.GATE_VERSION)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "verifier-orchestrator@5.0.0"