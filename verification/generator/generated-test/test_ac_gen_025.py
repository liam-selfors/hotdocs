# hotdocs-criterion: sha256:9d9c8108104e4e3c13c4fea6eb2dfa5f5f92df3f191f86e32c02c6d78f81f011
"""AC-GEN-025: the prompt names the real module and each declared asset
path before its first `## SPEC` line (R-GEN-015)."""

import re
from pathlib import Path

import pytest

import generator


COMPONENT_MD = """---
id: comp-widget-maker
title: Widget Maker
status: draft
owners: [pipeline-team]
depends_on: []
sealed: false
assets: [fake:static/app.txt]
---

# Widget Maker
"""

FAKE_ADAPTER = '''from pathlib import Path

KIND = "fake"


def layout_errors(asset_file):
    return ["bad"] if "bad" in Path(asset_file).read_text(encoding="utf-8") else []


def provision(repo_root):
    if (Path(repo_root) / "NO_ENV").exists():
        return {"ok": False, "reason": "fake needs fakeprog >= 2", "versions": {}, "lockfile_sha256": None}
    return {"ok": True, "reason": "", "versions": {"fakeprog": "2.0.0"}, "lockfile_sha256": None}
'''

PYTHON_ADAPTER = '''from pathlib import Path

KIND = "python"


def layout_errors(code_dir):
    return ["bad.py:1: SyntaxError: x"] if (Path(code_dir) / "bad.py").exists() else []


def provision(repo_root):
    return {"ok": True, "reason": "", "versions": {"python": "3.12"}, "lockfile_sha256": None, "interpreter": "/fake/python"}
'''

SECTIONS = [
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


class Bundle:
    """An object with the SpecBundle fields, readable by attribute or key."""

    _FIELDS = (
        "component_id",
        "spec_bundle_hash",
        "spec",
        "interface",
        "constraints",
        "dependency_interfaces",
        "dependency_context",
        "dependency_usage",
        "vars",
        "glossary",
        "hint_code",
        "spec_bundle_parts",
    )

    def __init__(self, **kwargs):
        for name in self._FIELDS:
            setattr(self, name, kwargs[name])

    def __getitem__(self, key):
        if key not in self._FIELDS:
            raise KeyError(key)
        return getattr(self, key)

    def get(self, key, default=None):
        return getattr(self, key) if key in self._FIELDS else default

    def keys(self):
        return list(self._FIELDS)

    def __iter__(self):
        return iter(self._FIELDS)

    def __len__(self):
        return len(self._FIELDS)

    def __contains__(self, key):
        return key in self._FIELDS


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def plant_fixture(repo_root):
    write(repo_root / "specs" / "components" / "widget-maker" / "component.md", COMPONENT_MD)
    definition = "# Fake\n"
    for name in SECTIONS:
        definition = definition + "\n## " + name + "\n\nx\n"
    write(repo_root / "specs" / "architecture" / "asset-kind-fake.md", definition)
    write(repo_root / "gen" / "kind-fake" / "kind_fake.py", FAKE_ADAPTER)
    write(repo_root / "gen" / "kind-python" / "kind_python.py", PYTHON_ADAPTER)


def test_ac_gen_025_prompt_names_module_and_assets_before_spec(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    plant_fixture(repo_root)

    bundle = Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "ab" * 32,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nmake() -> str",
        constraints="# Constraints\n\nNone.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="# Glossary",
        hint_code=None,
        spec_bundle_parts={},
    )

    prompts = []

    def mock_backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "def make():\n"
            + "    return 'widget'\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----BEGIN FILE " + nonce + ": static/app.txt-----\n"
            + "ok\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {
            "text": reply,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    result = generator.generate(
        bundle,
        "claude-sonnet-5",
        repo_root=repo_root,
        llm_backend=mock_backend,
    )

    assert field(result, "refused") is None
    assert len(prompts) == 1, "the mock model was not called exactly once"

    prompt = prompts[0]
    lines = prompt.split("\n")
    assert "## SPEC" in lines, "prompt has no '## SPEC' line"
    first_spec = lines.index("## SPEC")
    before_spec = "\n".join(lines[:first_spec])

    assert "widget_maker.py" in before_spec
    assert "static/app.txt" in before_spec