# hotdocs-criterion: sha256:c736ab1681c5878e48f4cde9e62420cfbe75ec653a4431b3c245e562650ca8a2
import kind_python


def test_ac_kpy_012_guidance_returns_new_exact_dict_each_call(monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    first = kind_python.guidance()
    second = kind_python.guidance()

    assert isinstance(first, dict)
    assert isinstance(second, dict)
    assert first == {"generator": "", "test_author": ""}
    assert second == {"generator": "", "test_author": ""}

    first["extra"] = "added"

    assert second == {"generator": "", "test_author": ""}
    assert "extra" not in second

    third = kind_python.guidance()
    assert third == {"generator": "", "test_author": ""}

    second["other"] = "added"
    assert first == {"generator": "", "test_author": "", "extra": "added"}
    assert third == {"generator": "", "test_author": ""}