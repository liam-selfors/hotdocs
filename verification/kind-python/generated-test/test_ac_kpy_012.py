# hotdocs-criterion: sha256:6d841b04a9b2add4523e8c24e7b6327c973b3da169f359c3a3f1b752ec3cb299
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