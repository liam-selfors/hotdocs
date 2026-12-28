# hotdocs-criterion: sha256:f198ef4d5fd0185cac5e5521790f290866ba8d7225a2a894c122bf59f612a615
import verifier_orchestrator


def test_gate_version_readable_without_verify(monkeypatch):
    calls_path = []

    def forbidden_verify(*args, **kwargs):
        calls_path.append(1)
        raise AssertionError("verify must not be called to read GATE_VERSION")

    monkeypatch.setattr(verifier_orchestrator, "verify", forbidden_verify)

    value = verifier_orchestrator.GATE_VERSION

    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"
    assert calls_path == []


def test_gate_version_is_module_attribute():
    assert hasattr(verifier_orchestrator, "GATE_VERSION")
    assert getattr(verifier_orchestrator, "GATE_VERSION") == "verifier-orchestrator@5.0.0"