# hotdocs-criterion: sha256:538924ab84fe42d378fae5c2515a42af76a87ddadb3312747e35e5472e8b3e31
import os

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 — a widget MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def test_network_error_reported_as_model_call_error(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    probe_log = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, probe_log)

    mock_log = tmp_path / "mock_calls.log"

    def mock_backend(*args, **kwargs):
        with open(mock_log, "a") as fh:
            fh.write("call\n")
        raise ConnectionError("down")

    result = test_author.author_test(
        _bundle(), "mock", 0, repo_root=repo_root, llm_backend=mock_backend
    )

    # The mock model was actually called.
    assert mock_log.exists()
    assert len(mock_log.read_text().splitlines()) >= 1

    # Then: non-null model_call_error, null file, cache_hit false.
    assert field(result, "model_call_error") is not None
    assert field(result, "file") is None
    assert field(result, "cache_hit") is False

    # A null file means nothing was written under verification/.
    verification = repo_root / "verification"
    written = []
    if verification.exists():
        for dirpath, _dirnames, filenames in os.walk(verification):
            for name in filenames:
                written.append(os.path.join(dirpath, name))
    assert written == []