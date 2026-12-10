# hotdocs-criterion: sha256:65194e1ece67b9db2efd1aa7f7ba13ab2125988dc30385895f3389aaeaef7f94
import verifier_orchestrator


def test_gate_version_is_readable_without_calling_verify():
    # Given the verifier-orchestrator module is imported
    # When GATE_VERSION is read, without calling verify
    value = verifier_orchestrator.GATE_VERSION
    # Then it equals "verifier-orchestrator@5.0.0"
    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"