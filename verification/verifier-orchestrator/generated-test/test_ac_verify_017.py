# hotdocs-criterion: sha256:5e26b8979b5ac41bc4375de7a3bb5e1149cf11d33da47f6ced4b5a8e53cf9fbe
import verifier_orchestrator


def test_gate_version_readable_without_calling_verify(monkeypatch):
    calls = []

    def guard(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("verify must not be called to read GATE_VERSION")

    monkeypatch.setattr(verifier_orchestrator, "verify", guard, raising=False)

    value = verifier_orchestrator.GATE_VERSION

    assert isinstance(value, str)
    assert value == "verifier-orchestrator@5.0.0"
    assert calls == []


def test_gate_version_module_attribute_value():
    assert getattr(verifier_orchestrator, "GATE_VERSION") == "verifier-orchestrator@5.0.0"