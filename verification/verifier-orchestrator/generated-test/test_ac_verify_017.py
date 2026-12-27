# hotdocs-criterion: sha256:77e3609f42b7800067f15a8c952c02e44058cd76af2754171f3498f0aaf03dd9
import verifier_orchestrator


def test_gate_version_readable_without_verify(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("verify must not be called to read GATE_VERSION")

    monkeypatch.setattr(verifier_orchestrator, "verify", refuse)

    value = verifier_orchestrator.GATE_VERSION

    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"