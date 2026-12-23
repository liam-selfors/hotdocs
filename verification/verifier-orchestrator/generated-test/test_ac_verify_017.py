# hotdocs-criterion: sha256:b06858fde8adf76c6f12df72571d4f3ea31fd4c0bb298593fc1f0ee6f8cab2a6
import verifier_orchestrator


def test_gate_version_readable_without_verify():
    # Read GATE_VERSION directly from the imported module, never calling verify.
    value = verifier_orchestrator.GATE_VERSION
    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"


def test_gate_version_is_module_level_attribute():
    # It is defined at module level, present in the module namespace on import.
    assert "GATE_VERSION" in vars(verifier_orchestrator)
    assert vars(verifier_orchestrator)["GATE_VERSION"] == "verifier-orchestrator@5.0.0"