# hotdocs-criterion: sha256:3011d630f60da92e04456ddf763134799a5cdc5ec69db8aacf9ef787fcc554d1
import json
from pathlib import Path

import pytest

import provenance_tracker_ui


def _fake_tracker_source(log_path, raise_value_error=False):
    src = ""
    src += "import json\n"
    src += "LOG = " + repr(str(log_path)) + "\n"
    src += "\n"
    src += "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None):\n"
    src += "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    src += "        f.write(json.dumps({'changed_ids': None if changed_ids is None else list(changed_ids), 'model': model, 'seed': seed}) + '\\n')\n"
    if raise_value_error:
        src += "    raise ValueError(" + repr("P-FAKE: capability provenance miss and no model given") + ")\n"
    src += "    return {\n"
    src += "        'scope': 'blast-radius' if changed_ids is not None else 'whole-corpus',\n"
    src += "        'ready': True,\n"
    src += "        'components': {},\n"
    src += "        'capabilities': {},\n"
    src += "        'secret_scan': None,\n"
    src += "        'not_ready_reasons': [],\n"
    src += "    }\n"
    src += "\n"
    src += "def last_requirement_failures(component_id, repo_root):\n"
    src += "    return []\n"
    return src


def _corpus_graph():
    return {
        "nodes": {},
        "edges": [],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }


def _make_repo(tmp_path, *, raise_value_error=False, graph_text=None, with_graph=True):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "check_readiness.log"
    fake_dir = repo_root / "gen" / "provenance-tracker"
    fake_dir.mkdir(parents=True)
    (fake_dir / "provenance_tracker.py").write_text(
        _fake_tracker_source(log_path, raise_value_error), encoding="utf-8"
    )
    if with_graph:
        ver = repo_root / "verification"
        ver.mkdir()
        text = graph_text if graph_text is not None else json.dumps(_corpus_graph())
        (ver / "corpus-graph.json").write_text(text, encoding="utf-8")
    return repo_root, log_path


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _printed_path(stdout, expected):
    target = expected.resolve()
    for line in stdout.splitlines():
        line = line.strip()
        if line and Path(line).resolve() == target:
            return True
    return False


def test_build_equals_form_comma_separated_changed(tmp_path, capsys):
    repo_root, log_path = _make_repo(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
        "--changed=comp-foo,comp-bar",
    ])
    captured = capsys.readouterr()
    assert code == 0
    index = out_dir / "index.html"
    assert index.is_file()
    assert _printed_path(captured.out, index), captured.out
    calls = _calls(log_path)
    assert len(calls) == 1
    assert calls[0]["changed_ids"] == ["comp-foo", "comp-bar"]


def test_build_space_form_with_model_and_seed(tmp_path, capsys):
    repo_root, log_path = _make_repo(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root", str(repo_root),
        "--out", str(out_dir),
        "--changed", "comp-foo",
        "--model", "fake-model",
        "--seed", "3",
    ])
    capsys.readouterr()
    assert code == 0
    assert (out_dir / "index.html").is_file()
    calls = _calls(log_path)
    assert len(calls) == 1
    assert calls[0]["changed_ids"] == ["comp-foo"]
    assert calls[0]["model"] == "fake-model"
    assert calls[0]["seed"] == 3
    assert isinstance(calls[0]["seed"], int)


def test_build_default_out_dir(tmp_path, capsys):
    repo_root, _ = _make_repo(tmp_path)
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
    ])
    captured = capsys.readouterr()
    assert code == 0
    index = repo_root / ".hotdocs" / "ui" / "index.html"
    assert index.is_file()
    assert _printed_path(captured.out, index), captured.out


def test_build_invalid_corpus_graph_json_returns_1(tmp_path, capsys):
    repo_root, _ = _make_repo(tmp_path, graph_text="{ this is not json")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
    ])
    capsys.readouterr()
    assert code == 1


def test_build_check_readiness_value_error_returns_2(tmp_path, capsys):
    repo_root, _ = _make_repo(tmp_path, raise_value_error=True)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
    ])
    capsys.readouterr()
    assert code == 2


def test_build_unknown_argument_returns_2(tmp_path, capsys):
    repo_root, _ = _make_repo(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
        "--hotdocs-smoke-unknown",
    ])
    capsys.readouterr()
    assert code == 2


def test_build_missing_corpus_graph_usage_error(tmp_path, capsys):
    repo_root, _ = _make_repo(tmp_path, with_graph=False)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    code = provenance_tracker_ui.main([
        "track", "ui", "build",
        "--repo-root=" + str(repo_root),
        "--out=" + str(out_dir),
    ])
    captured = capsys.readouterr()
    assert code == 2
    lines = captured.err.splitlines()
    assert lines, "expected a usage error on stderr"
    first = lines[0]
    assert first.startswith("usage error: missing "), first
    assert first.endswith(
        "verification/corpus-graph.json; run hotdocs corpus-graph build first"
    ), first
    assert "  " not in first, first


def test_serve_returns_2(tmp_path, capsys):
    _make_repo(tmp_path)
    code = provenance_tracker_ui.main(["track", "ui", "serve"])
    capsys.readouterr()
    assert code == 2


@pytest.mark.parametrize("flag", ["--changed", "--repo-root", "--out", "--model", "--seed"])
def test_flag_last_without_value_returns_2(tmp_path, capsys, flag):
    repo_root, _ = _make_repo(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    argv = ["track", "ui", "build"]
    if flag != "--repo-root":
        argv.append("--repo-root=" + str(repo_root))
    if flag != "--out":
        argv.append("--out=" + str(out_dir))
    argv.append(flag)
    code = provenance_tracker_ui.main(argv)
    capsys.readouterr()
    assert code == 2