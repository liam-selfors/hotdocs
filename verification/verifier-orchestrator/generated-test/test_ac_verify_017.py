# hotdocs-criterion: sha256:567d545c68f1f34283ee80ab3a00da0da8255a0b4b4b81ce3b09cb37ef783f69
import verifier_orchestrator


def test_gate_version_is_readable_without_calling_verify():
    # Read the module-level constant directly; verify is never called.
    value = verifier_orchestrator.GATE_VERSION
    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"


def test_gate_version_is_a_module_attribute():
    assert hasattr(verifier_orchestrator, "GATE_VERSION")
    assert getattr(verifier_orchestrator, "GATE_VERSION") == "verifier-orchestrator@5.0.0"