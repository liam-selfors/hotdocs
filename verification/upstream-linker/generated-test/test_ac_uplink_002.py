# hotdocs-criterion: sha256:94e4b98250faaab87310287fa76c723b7531c2821772861728a68fd28052aec8
import pytest

import upstream_linker


ENTRY_MSG = "hotdocs.toml: upstream entry 1 needs exactly a name and a distribution"
LIST_MSG = "hotdocs.toml: upstream must be a list of [[upstream]] tables"


def _write_toml(repo_root, text):
    repo_root.mkdir(parents=True, exist_ok=True)
    (repo_root / "hotdocs.toml").write_text(text, encoding="utf-8")


def _raise_message(repo_root):
    with pytest.raises(upstream_linker.UpstreamError) as excinfo:
        upstream_linker.load_upstreams(repo_root)
    return str(excinfo.value)


def test_invalid_toml_message_starts_with_prefix(tmp_path):
    repo_root = tmp_path / "proj"
    _write_toml(repo_root, "upstream = [\n")
    message = _raise_message(repo_root)
    assert message.startswith("hotdocs.toml is not valid TOML: ")


@pytest.mark.parametrize(
    "text, expected",
    [
        ('upstream = "dmt"\n', LIST_MSG),
        ('upstream = ["dmt"]\n', LIST_MSG),
        ('[[upstream]]\nname = "up"\n', ENTRY_MSG),
        (
            '[[upstream]]\nname = "up"\ndistribution = "upfoo"\n\n'
            '[[upstream]]\nname = "b"\ndistribution = "x"\npath = "../b"\n',
            "hotdocs.toml: upstream entry 2 needs exactly a name and a distribution",
        ),
        ('[[upstream]]\nname = "up"\ndistribution = ""\n', ENTRY_MSG),
        ('[[upstream]]\nname = "up"\ndistribution = 3\n', ENTRY_MSG),
        (
            '[[upstream]]\nname = "up"\ndistribution = "a"\n\n'
            '[[upstream]]\nname = "up"\ndistribution = "b"\n',
            "hotdocs.toml: upstream 'up' is declared twice",
        ),
    ],
)
def test_exact_messages(tmp_path, text, expected):
    repo_root = tmp_path / "proj"
    _write_toml(repo_root, text)
    assert _raise_message(repo_root) == expected


@pytest.mark.parametrize("name", ["Up", "a--b", "9a", "a-", "hotdocs"])
def test_invalid_names(tmp_path, name):
    repo_root = tmp_path / "proj"
    text = '[[upstream]]\nname = "' + name + '"\ndistribution = "x"\n'
    _write_toml(repo_root, text)
    expected = "hotdocs.toml: upstream name '" + name + "' is not valid"
    assert _raise_message(repo_root) == expected