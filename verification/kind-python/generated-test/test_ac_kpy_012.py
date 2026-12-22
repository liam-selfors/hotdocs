# hotdocs-criterion: sha256:1c2b240b71411cc3fd47498bcd25d0356053921acaf3bd40b2f0290721eb3040
import kind_python


def test_ac_kpy_012_guidance_returns_new_exact_dict(monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    first = kind_python.guidance()
    second = kind_python.guidance()

    expected = {"generator": "", "test_author": ""}
    assert isinstance(first, dict)
    assert isinstance(second, dict)
    assert first == expected
    assert second == expected

    # Each call returns a new dict: adding a key to one leaves the other unchanged.
    first["extra"] = "added"
    assert second == expected
    assert "extra" not in second

    # And a further call is not affected either.
    third = kind_python.guidance()
    assert third == expected