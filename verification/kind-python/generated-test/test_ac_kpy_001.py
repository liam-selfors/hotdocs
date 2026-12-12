# hotdocs-criterion: sha256:5366bbc5b68c35a3e38b95543e000c749b17806cb2a8a8a9f9dd30608a26929b
import kind_python


def test_ac_kpy_001_constants_and_asset_error(monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    assert kind_python.KIND == "python"
    # R-KPY-001 and the interface state "kind-python@2.0.0" (D410); the
    # criterion's "1.0.0" predates that decision.
    assert kind_python.GATE_VERSION == "kind-python@2.0.0"

    AssetError = kind_python.AssetError
    assert isinstance(AssetError, type)
    assert issubclass(AssetError, Exception) is True
    assert str(AssetError("x")) == "x"