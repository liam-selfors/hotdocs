# hotdocs-criterion: sha256:0d120662349ba37c80c2e3258e7ded4a02c12765eb82a6a5c2d68a3105d34df1
import inspect

import kind_python


def test_ac_kpy_001_constants_and_asset_error(monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    assert kind_python.KIND == "python"

    # AC-KPY-001's Then clause still reads "kind-python@1.0.0", but the
    # requirement it covers (R-KPY-001) and the interface both state
    # "kind-python@2.0.0" (D410); the criterion text is stale.
    assert kind_python.GATE_VERSION == "kind-python@2.0.0"

    AssetError = kind_python.AssetError
    assert inspect.isclass(AssetError)
    assert issubclass(AssetError, Exception) is True

    err = AssetError("x")
    assert isinstance(err, Exception)
    assert str(err) == "x"