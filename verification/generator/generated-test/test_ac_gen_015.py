# hotdocs-criterion: sha256:8d14091d5488a5391b9651fe1e8e03893399e4fa4da81b6c990e0daae6fee23b
"""AC-GEN-015 (R-GEN-014): generate loads cache-manager from the repo_root
passed in on every call, registering it in sys.modules before it runs."""

import re
from pathlib import Path

import generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def cache_manager_source(files):
    return (
        "from __future__ import annotations\n"
        "\n"
        "from dataclasses import dataclass\n"
        "\n"
        "FILES = " + repr(files) + "\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class CacheKey:\n"
        "    spec_bundle_hash: str\n"
        "    gate_inputs_hash: str\n"
        "    gate_version: str\n"
        "    model_pin: str\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class CachedResult:\n"
        "    gate_type: str\n"
        "    payload: dict\n"
        "    stored_at: str\n"
        "\n"
        "\n"
        "class Miss:\n"
        "    def __eq__(self, other):\n"
        "        return isinstance(other, Miss)\n"
        "\n"
        "    def __hash__(self):\n"
        "        return 0\n"
        "\n"
        "\n"
        "def now_iso():\n"
        "    return " + repr("2026-01-01T00:00:00Z") + "\n"
        "\n"
        "\n"
        "def get(cache_key, *, repo_root=None):\n"
        "    model = cache_key['model_pin'] if isinstance(cache_key, dict) else getattr(cache_key, 'model_pin', None)\n"
        "    return CachedResult(\n"
        "        gate_type=" + repr("generator") + ",\n"
        "        payload={\n"
        "            'component_id': " + repr("comp-widget-maker") + ",\n"
        "            'model': model,\n"
        "            'prompt_version': " + repr("v12") + ",\n"
        "            'files': dict(FILES),\n"
        "        },\n"
        "        stored_at=now_iso(),\n"
        "    )\n"
        "\n"
        "\n"
        "def put(cache_key, result, *, repo_root=None):\n"
        "    return None\n"
    )


def make_repo(root, files):
    root.mkdir(parents=True, exist_ok=True)
    cm_dir = root / "gen" / "cache-manager"
    cm_dir.mkdir(parents=True)
    (cm_dir / "cache_manager.py").write_text(cache_manager_source(files), encoding="utf-8")
    kp_dir = root / "gen" / "kind-python"
    kp_dir.mkdir(parents=True)
    (kp_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")
    return root


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "spec": "# Widget Maker\n\nMakes widgets.",
        "interface": "widget_maker module.",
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


def test_ac_gen_015_each_call_loads_its_own_repo_roots_cache_manager(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    first_files = {"widget_maker.py": "A = 1\n"}
    second_files = {"widget_maker.py": "B = 2\n"}
    first_root = make_repo(tmp_path / "first", first_files)
    second_root = make_repo(tmp_path / "second", second_files)

    calls = []

    def mock_model(prompt, model, **params):
        calls.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    first = generator.generate(
        make_bundle(), "mock-model", repo_root=first_root, llm_backend=mock_model
    )
    second = generator.generate(
        make_bundle(), "mock-model", repo_root=second_root, llm_backend=mock_model
    )

    assert dict(field(first, "files")) == {"widget_maker.py": "A = 1\n"}
    assert field(first, "cache_hit") is True
    assert dict(field(second, "files")) == {"widget_maker.py": "B = 2\n"}
    assert field(second, "cache_hit") is True
    assert calls == []