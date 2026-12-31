# hotdocs-criterion: sha256:f4702cb020bf9b89c0ed775cb31a605f7610369866262d28903df2ee10d7a9ec
import re
from pathlib import Path

import generator


FAKE_PYTHON_ADAPTER = (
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _make_bundle():
    return {
        "component_id": "comp-foo-bar",
        "spec_bundle_hash": "sha256:" + "b" * 64,
        "spec": "# Foo Bar\n\nA component.",
        "interface": "# Library\n\nVALUE: int",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
        "indirect_code": {},
        "testing_hash": "",
    }


def _block(nonce, path, text):
    return (
        "-----BEGIN FILE " + nonce + ": " + path + "-----\n"
        + text + "\n"
        + "-----END FILE " + nonce + "-----\n"
    )


def test_ac_gen_021(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    (adapter_dir / "kind_python.py").write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")

    calls = []

    def mock_backend(prompt, model, **params):
        calls.append(1)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            _block(nonce, "foo-bar/foo_bar.py", "VALUE = 1")
            + _block(nonce, "gen/foo-bar/helpers/__init__.py", "HELPER = 2")
            + _block(nonce, "foo_bar_extra.py", "EXTRA = 3")
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        _make_bundle(), "mock-model", repo_root=repo_root, llm_backend=mock_backend
    )

    assert calls, "mock model was never called"
    assert field(result, "model_call_error") is None, field(result, "model_call_error")
    assert field(result, "refused") is None

    out = repo_root / "gen" / "foo-bar"
    assert (out / "foo_bar.py").is_file()
    assert (out / "helpers" / "__init__.py").is_file()
    assert (out / "foo_bar_extra.py").is_file()
    assert not (out / "foo-bar").exists()
    assert not (out / "gen").exists()