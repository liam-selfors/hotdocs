# hotdocs-criterion: sha256:5719b690b4cf7f7f3696e92ce65655406dc7ea9cbdd81a93a7b2705c3a06322c
"""AC-GEN-012: a timeout from llm-endpoint is returned after exactly one call,
with no retry, no files and nothing written under gen/ (R-GEN-011)."""

from pathlib import Path

import generator


PYTHON_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = \"python\"\n"
    "\n"
    "\n"
    "def layout_errors(code_dir):\n"
    "    return [\"bad.py:1: SyntaxError: x\"] if (Path(code_dir) / \"bad.py\").exists() else []\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"python\": \"3.12\"}, \"lockfile_sha256\": None, \"interpreter\": \"/fake/python\"}\n"
)


class Bundle(dict):
    """A SpecBundle stand-in that reads both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "a" * 64,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nVALUE: int",
        constraints="None.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=None,
        spec_bundle_parts={},
        indirect_code={},
        testing_hash="",
    )


def snapshot(root):
    result = {}
    if not root.exists():
        return result
    for p in sorted(root.rglob("*")):
        if "__pycache__" in p.parts:
            continue
        rel = p.relative_to(root).as_posix()
        result[rel] = p.read_bytes() if p.is_file() else None
    return result


def test_ac_gen_012_timeout_is_returned_after_one_call(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")

    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")

    error = {"category": "timeout", "message": "timed out"}

    def mock_model(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("call\n")
        return {
            "text": None,
            "model": model,
            "backend": "mock",
            "model_call_error": {"category": "timeout", "message": "timed out"},
        }

    gen_dir = repo_root / "gen"
    before = snapshot(gen_dir)

    result = generator.generate(
        make_bundle(),
        "claude-sonnet-5",
        None,
        repo_root=repo_root,
        llm_backend=mock_model,
    )

    assert field(result, "model_call_error") == error
    assert field(result, "files") == {}
    assert field(result, "cache_hit") is False

    after = snapshot(gen_dir)
    assert after == before
    assert not (gen_dir / "widget-maker").exists()

    calls = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]
    assert len(calls) == 1