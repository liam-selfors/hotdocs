# hotdocs-criterion: sha256:0739e69a8a015e46ffb85b3d190f735673a3685762f924edf31480155d99bf0f
"""AC-GEN-019 (covers R-GEN-018): the prompt always tells the candidate to
resolve every dynamic dependency load from repo_root (never a bare import,
a sys.modules lookup or a __file__-relative path), falling back to the tool
root only when absent; and generate itself, given a repo_root with no gen/
directory, still completes by loading its own dependencies from the tool
root."""

import dataclasses
import hashlib
import re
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclasses.dataclass
class Bundle:
    component_id: str
    spec_bundle_hash: str
    spec: str
    interface: str
    constraints: str
    dependency_interfaces: dict = dataclasses.field(default_factory=dict)
    dependency_context: dict = dataclasses.field(default_factory=dict)
    dependency_usage: dict = dataclasses.field(default_factory=dict)
    vars: dict = dataclasses.field(default_factory=dict)
    glossary: str = ""
    hint_code: object = None
    spec_bundle_parts: dict = dataclasses.field(default_factory=dict)

    def __getitem__(self, key):
        if key not in self.keys():
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self.keys() else default

    def keys(self):
        return [f.name for f in dataclasses.fields(self)]

    def __contains__(self, key):
        return key in self.keys()

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())


def make_bundle(tag):
    digest = hashlib.sha256(tag.encode("utf-8")).hexdigest()
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + digest,
        spec="Widget Maker makes widgets.",
        interface="make() returns a widget.",
        constraints="None.",
        spec_bundle_parts={"spec": "sha256:" + digest, "dependency_code": "sha256:" + digest},
    )


def make_mock(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "def make():\n    return 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def test_prompt_instructs_dependency_loads_resolve_from_repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")

    bundle = make_bundle("ac-gen-019-prompt")
    assert bundle.hint_code is None  # cold mode

    prompts = []
    result = generator.generate(
        bundle, "claude-sonnet-5", repo_root=repo_root, llm_backend=make_mock(prompts)
    )

    assert len(prompts) == 1, "the mock model must have been called exactly once"
    prompt = prompts[0]

    # None of these words come from the bundle itself, so the generator's own
    # instructions must supply them, even with no dependency usage at all.
    assert "repo_root" in prompt
    assert "sys.modules" in prompt
    assert "__file__" in prompt
    assert "import" in prompt
    assert "gen/" in prompt
    lower = prompt.lower()
    assert re.search(r"tool['\u2019]?s?\s+(own\s+)?root", lower), (
        "prompt must name the tool root fallback"
    )

    assert field(result, "refused") is None
    assert field(result, "model_call_error") is None
    assert field(result, "files")


def test_generate_without_gen_dir_loads_dependencies_from_tool_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    assert not (repo_root / "gen").exists()

    prompts = []
    result = generator.generate(
        make_bundle("ac-gen-019-tool-root"),
        "claude-sonnet-5",
        repo_root=repo_root,
        llm_backend=make_mock(prompts),
    )

    assert len(prompts) == 1, "generate must reach the model through the tool's own llm-endpoint"
    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    files = field(result, "files")
    assert files
    assert any(Path(p).name == "widget_maker.py" for p in files)
    assert field(result, "cache_hit") is False