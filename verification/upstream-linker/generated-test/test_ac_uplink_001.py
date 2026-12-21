# hotdocs-criterion: sha256:c4cac3d16c7e6a70d09adf32a875fd334a7ab70756a1d4fc059484d3f4c4ceee
import upstream_linker


TOML_UP = '[llm]\nprovider = "claude-cli"\nmodel = "m"\n\n[[upstream]]\nname = "up"\ndistribution = "upfoo"\n'


def write_project(repo_root, depends_on, toml):
    comp = repo_root / "specs" / "components" / "app"
    comp.mkdir(parents=True, exist_ok=True)
    (comp / "component.md").write_text(
        "---\nid: comp-app\ndepends_on: " + depends_on + "\n---\n\n# App\n"
    )
    if toml is not None:
        (repo_root / "hotdocs.toml").write_text(toml)


def test_no_hotdocs_toml_gives_empty_list(tmp_path):
    repo_root = tmp_path / "proj"
    write_project(repo_root, "[]", None)
    assert not (repo_root / "hotdocs.toml").exists()
    assert upstream_linker.load_upstreams(repo_root) == []


def test_toml_without_upstream_key_gives_empty_list(tmp_path):
    repo_root = tmp_path / "proj"
    write_project(repo_root, "[]", '[llm]\nprovider = "claude-cli"\nmodel = "m"\n')
    assert upstream_linker.load_upstreams(repo_root) == []


def test_upstreams_returned_in_file_order(tmp_path):
    repo_root = tmp_path / "proj"
    toml = TOML_UP + '\n[[upstream]]\nname = "other-one"\ndistribution = "Other.Dist"\n'
    write_project(repo_root, "[up:comp-foo]", toml)
    result = upstream_linker.load_upstreams(repo_root)
    assert isinstance(result, list)
    assert result == [
        {"name": "up", "distribution": "upfoo"},
        {"name": "other-one", "distribution": "Other.Dist"},
    ]