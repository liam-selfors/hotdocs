# hotdocs-criterion: sha256:19a2dab67f111769a2100a1dab6303d173dda51329c338e082aadc4eaa9c1004
"""AC-GEN-015: generate loads cache-manager per call from its own repo_root,
registering it in sys.modules before exec so its dataclasses resolve."""

import re
from pathlib import Path

import generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def make_bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "a" * 64,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nmake() -> int",
        constraints="",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=None,
        spec_bundle_parts={},
    )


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

COMPONENT_MD = (
    "---\n"
    "id: comp-widget-maker\n"
    "title: Widget Maker\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: false\n"
    "---\n"
    "\n"
    "# Widget Maker\n"
)


def cache_manager_source(tag, log_path):
    return (
        "from __future__ import annotations\n"
        "\n"
        "import dataclasses\n"
        "from datetime import datetime, timezone\n"
        "\n"
        "TAG = " + repr(tag) + "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class CacheKey:\n"
        "    spec_bundle_hash: str\n"
        "    gate_inputs_hash: str\n"
        "    gate_version: str\n"
        "    model_pin: str\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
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
        "class SchemaValidationError(ValueError):\n"
        "    pass\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def get(cache_key, *, repo_root=None):\n"
        "    _log(TAG + ' get ' + str(isinstance(cache_key, CacheKey)))\n"
        "    return Miss()\n"
        "\n"
        "\n"
        "def put(cache_key, result, *, repo_root=None):\n"
        "    _log(TAG + ' put')\n"
        "    return None\n"
        "\n"
        "\n"
        "def now_iso():\n"
        "    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')\n"
        "\n"
        "\n"
        "def stats(*, repo_root=None):\n"
        "    return {'entry_count': 0}\n"
        "\n"
        "\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )


def make_repo(root, tag, log_path):
    root.mkdir(parents=True)
    (root / "gen" / "kind-python").mkdir(parents=True)
    (root / "gen" / "kind-python" / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")
    (root / "gen" / "cache-manager").mkdir(parents=True)
    (root / "gen" / "cache-manager" / "cache_manager.py").write_text(
        cache_manager_source(tag, log_path), encoding="utf-8"
    )
    comp = root / "specs" / "components" / "widget-maker"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(COMPONENT_MD, encoding="utf-8")
    return root


def mock_backend(prompt, model, **params):
    nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
    text = (
        "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
        "def make():\n"
        "    return 1\n"
        "-----END FILE " + nonce + "-----\n"
        "-----END REPLY " + nonce + "-----\n"
    )
    return {"text": text, "model": model, "backend": "mock", "model_call_error": None}


def read_log(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_ac_gen_015_each_call_loads_its_own_cache_manager(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    log_path = tmp_path / "cache_calls.log"
    root_a = make_repo(tmp_path / "repo_a", "A", log_path)
    root_b = make_repo(tmp_path / "repo_b", "B", log_path)

    # First call: must not raise, and must use repo A's cache-manager.
    result_a = generator.generate(
        make_bundle(), "mock-model", repo_root=root_a, llm_backend=mock_backend
    )
    assert field(result_a, "model_call_error") is None
    assert field(result_a, "refused") is None
    assert field(result_a, "files")
    lines_after_a = read_log(log_path)
    assert lines_after_a, "repo A's cache-manager was never called"
    assert all(line.startswith("A ") for line in lines_after_a), lines_after_a
    assert "A get True" in lines_after_a

    # Second call, same process, different repo_root: must use repo B's code.
    result_b = generator.generate(
        make_bundle(), "mock-model", repo_root=root_b, llm_backend=mock_backend
    )
    assert field(result_b, "model_call_error") is None
    assert field(result_b, "refused") is None
    assert field(result_b, "files")
    lines_after_b = read_log(log_path)
    new_lines = lines_after_b[len(lines_after_a):]
    assert new_lines, "repo B's cache-manager was never called"
    assert all(line.startswith("B ") for line in new_lines), new_lines
    assert "B get True" in new_lines