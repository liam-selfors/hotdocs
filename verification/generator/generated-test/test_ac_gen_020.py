# hotdocs-criterion: sha256:98b98de05e71a136191db6d47407281a73bec0ebb07a4722501115bdf95396ee
import re

import generator


def _field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "VALUE: int",
        "constraints": "None.",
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


def test_prompt_instructs_dual_access_for_dependency_values(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    (adapter_dir / "kind_python.py").write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")

    recorded = []

    def mock_backend(prompt, model, **params):
        recorded.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = generator.generate(
        _bundle(), "claude-sonnet-5", repo_root=repo_root, llm_backend=mock_backend
    )

    assert _field(result, "cache_hit") is False
    assert len(recorded) == 1
    prompt = recorded[0]

    lines = prompt.split("\n")
    assert "## SPEC" in lines
    fixed = "\n".join(lines[: lines.index("## SPEC")])

    assert "top-level return value" in fixed
    assert "dual dict-or-attribute access" in fixed