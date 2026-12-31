# hotdocs-criterion: sha256:f9b99ee8220f7d69e7cbb578b9aeb2f92dfa2fe32457241cce328c78102a134c
import verifier_orchestrator


def test_gate_version_is_readable_without_calling_verify():
    # Read the module-level constant directly; verify is never called.
    value = verifier_orchestrator.GATE_VERSION
    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"


def test_gate_version_is_a_module_attribute():
    assert hasattr(verifier_orchestrator, "GATE_VERSION")
    assert getattr(verifier_orchestrator, "GATE_VERSION") == "verifier-orchestrator@5.0.0"