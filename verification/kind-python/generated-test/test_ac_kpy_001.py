# hotdocs-criterion: sha256:8c763a73f937c479de8ba6659599a9300bdd531dec3e83918210f2ca879be4ff
import kind_python


def test_ac_kpy_001_constants_and_asset_error(monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    assert kind_python.KIND == "python"
    assert isinstance(kind_python.KIND, str)

    # R-KPY-001 and the interface both state "kind-python@2.0.0" (D410).
    assert kind_python.GATE_VERSION == "kind-python@2.0.0"
    assert isinstance(kind_python.GATE_VERSION, str)

    AssetError = kind_python.AssetError
    assert isinstance(AssetError, type)
    assert issubclass(AssetError, Exception) is True

    err = AssetError("x")
    assert isinstance(err, Exception)
    assert str(err) == "x"