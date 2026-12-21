# hotdocs-criterion: sha256:bf7e0397ceaf5fc1f63250341a8adc2613f16e9b59161578c13347eddddd64e8
import kind_python


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def test_ac_kpy_016_flush_keyword_constants_are_not_sites(tmp_path, monkeypatch):
    monkeypatch.delenv("HOTDOCS_PYTHON", raising=False)

    d = tmp_path / "out"
    d.mkdir(parents=True, exist_ok=True)
    source = (
        "def report(line, verbose):\n"
        "    print(line, flush=True)\n"
        "    log(line, flush=False, quiet=True)\n"
        "    return verbose is True\n"
    )
    (d / "out.py").write_text(source, encoding="utf-8")

    sites = kind_python.strength_sites(d)

    descriptions = [field(site, "description") for site in sites]
    assert descriptions == [
        "out.py:4: verbose is True -> verbose is not True",
        "out.py:4: True -> False",
        "out.py:3: True -> False",
    ]

    # No site comes from either flush= keyword value.
    assert not any("flush" in desc for desc in descriptions)
    assert not any(desc.startswith("out.py:2:") for desc in descriptions)
    assert "out.py:3: False -> True" not in descriptions

    # strength_sites undoes every change it makes: the file is unchanged.
    assert (d / "out.py").read_text(encoding="utf-8") == source