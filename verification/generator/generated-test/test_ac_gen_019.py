# hotdocs-criterion: sha256:fe2f212b6fafbbaa72cfef1526ef86dbd1438d34e10fdea8e2553917f948e7bc
"""AC-GEN-019 (covers R-GEN-018): the prompt's dynamic-dependency-load
instruction, and generate resolving its own dependencies from the tool root
when repo_root has no gen/ directory."""

import re
from dataclasses import dataclass, field as dc_field, fields as dc_fields
from pathlib import Path

import pytest

import generator


FAKE_PYTHON_ADAPTER = '''from pathlib import Path

KIND = "python"


def layout_errors(code_dir):
    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}
'''

REQUIRED_WORDS = [
    "sys.modules",
    "__file__",
    "repo_root",
    "gen/<dep-slug>/",
    "source_path",
    "tool root",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclass
class Bundle:
    component_id: str
    spec_bundle_hash: str
    spec: str
    interface: str
    constraints: str
    dependency_interfaces: dict = dc_field(default_factory=dict)
    dependency_context: dict = dc_field(default_factory=dict)
    dependency_usage: dict = dc_field(default_factory=dict)
    vars: dict = dc_field(default_factory=dict)
    glossary: str = ""
    hint_code: object = None
    spec_bundle_parts: dict = dc_field(default_factory=dict)
    indirect_code: dict = dc_field(default_factory=dict)
    testing_hash: str = ""

    def __getitem__(self, key):
        if key not in self.keys():
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self.keys() else default

    def keys(self):
        return [f.name for f in dc_fields(self)]

    def __iter__(self):
        return iter(self.keys())

    def __contains__(self, key):
        return key in self.keys()

    def __len__(self):
        return len(self.keys())


def make_bundle(hash_char="a", dependency_usage=None):
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + hash_char * 64,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nVALUE: int",
        constraints="None.",
        dependency_usage=dict(dependency_usage or {}),
        glossary="# Glossary",
        hint_code=None,
    )


def make_mock(recorded):
    def backend(prompt, model, **params):
        recorded.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "VALUE = 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


@pytest.fixture(autouse=True)
def _no_cache_store(monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)


@pytest.mark.parametrize(
    "dependency_usage",
    [{}, {"comp-bar": "module bar: gen/bar/bar.py\n\ndef bar_get(key: str) -> dict"}],
    ids=["no-dependency-usage", "with-dependency-usage"],
)
def test_prompt_instructs_dynamic_loads_resolve_from_repo_root(tmp_path, dependency_usage):
    repo_root = tmp_path / "repo"
    adapter = repo_root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(FAKE_PYTHON_ADAPTER, encoding="utf-8")

    recorded = []
    hash_char = "a" if not dependency_usage else "b"
    result = generator.generate(
        make_bundle(hash_char, dependency_usage),
        "claude-sonnet-5",
        repo_root=repo_root,
        llm_backend=make_mock(recorded),
    )

    assert field(result, "refused") is None
    assert len(recorded) == 1
    prompt = recorded[0]

    lines = prompt.split("\n")
    assert "## SPEC" in lines
    fixed = "\n".join(lines[: lines.index("## SPEC")])

    for word in REQUIRED_WORDS:
        assert word in fixed, "fixed instructions lack " + repr(word)


def test_generate_without_gen_dir_loads_dependencies_from_tool_root(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    assert not (repo_root / "gen").exists()

    recorded = []
    result = generator.generate(
        make_bundle("c"),
        "claude-sonnet-5",
        repo_root=repo_root,
        llm_backend=make_mock(recorded),
    )

    assert field(result, "model_call_error") is None
    assert field(result, "refused") is None
    files = field(result, "files")
    assert "widget_maker.py" in files
    assert files["widget_maker.py"] == "VALUE = 1\n"

    written = repo_root / "gen" / "widget-maker" / "widget_maker.py"
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == "VALUE = 1\n"
    assert len(recorded) == 1