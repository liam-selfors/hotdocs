# hotdocs-criterion: sha256:9c52c83bc896dac5121eb9d48fc5e801fc123d06922dbb66178cbf8fe45092a0
import verifier_orchestrator


def test_gate_version_readable_without_verify(monkeypatch):
    calls = []

    def guard(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("verify must not be called to read GATE_VERSION")

    monkeypatch.setattr(verifier_orchestrator, "verify", guard)

    value = verifier_orchestrator.GATE_VERSION

    assert calls == []
    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"


def test_gate_version_is_module_attribute():
    assert hasattr(verifier_orchestrator, "GATE_VERSION")
    assert getattr(verifier_orchestrator, "GATE_VERSION") == "verifier-orchestrator@5.0.0"