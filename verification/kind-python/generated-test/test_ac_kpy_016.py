# hotdocs-criterion: sha256:90f91568c963816af0a3a9245f87f833046b3a9fcb545605c990355ab11881a3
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

    # strength_sites undoes every change it makes while listing sites.
    assert (d / "out.py").read_text(encoding="utf-8") == source