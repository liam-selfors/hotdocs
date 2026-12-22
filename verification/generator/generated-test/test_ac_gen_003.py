# hotdocs-criterion: sha256:07ba1405d18b56245563aa55ff06cd7c2a3427da05aeac5746c4ef26a05ffd00
import hashlib
import re
import uuid
from pathlib import Path

import pytest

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

EXPECTED_PROMPT_VERSION = "v12"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_repo(root):
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    comp = root / "specs" / "components" / "widget-maker" / "component.md"
    comp.parent.mkdir(parents=True, exist_ok=True)
    comp.write_text(COMPONENT_MD, encoding="utf-8")
    return root


def make_bundle(tag):
    digest = hashlib.sha256(("ac-gen-003-" + tag + "-" + uuid.uuid4().hex).encode("utf-8")).hexdigest()
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + digest,
        "spec": "# Widget Maker\n\nMakes widgets (" + tag + ").",
        "interface": "make_widget() -> int",
        "constraints": "None.",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "Widget: a thing.",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def ok_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "Here is the code.\n"
            + "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            + "def make_widget():\n"
            + "    return 1\n"
            + "-----END FILE " + nonce + "-----\n"
            + "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}
    return backend


def error_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        return {
            "text": None,
            "model": model,
            "backend": "mock",
            "model_call_error": {"category": "network", "message": "mock network down"},
        }
    return backend


def declared_version(prompt):
    for line in prompt.split("\n"):
        if line.startswith("PROMPT_VERSION: "):
            return line[len("PROMPT_VERSION: "):].strip()
    return None


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = make_repo(tmp_path / "repo")
    monkeypatch.chdir(root)
    return root


def assert_frozen_version(result, prompts):
    pv = field(result, "prompt_version")
    assert pv == EXPECTED_PROMPT_VERSION
    if hasattr(generator, "PROMPT_VERSION"):
        assert pv == generator.PROMPT_VERSION
    for prompt in prompts:
        assert declared_version(prompt) == pv


@pytest.mark.parametrize("retry_feedback", [None, ["R-WIDGET-001"], ["R-WIDGET-002", "interface drift: make_widget missing"]])
def test_fresh_generation_prompt_version_matches_template(repo_root, retry_feedback):
    prompts = []
    result = generator.generate(
        make_bundle("fresh"),
        "mock-model",
        retry_feedback,
        repo_root=repo_root,
        llm_backend=ok_backend(prompts),
    )
    assert len(prompts) == 1
    assert field(result, "cache_hit") is False
    assert field(result, "files")
    assert_frozen_version(result, prompts)


def test_model_call_error_result_prompt_version_matches_template(repo_root):
    prompts = []
    result = generator.generate(
        make_bundle("error"),
        "mock-model",
        repo_root=repo_root,
        llm_backend=error_backend(prompts),
    )
    assert field(result, "model_call_error") is not None
    assert_frozen_version(result, prompts)


def test_cache_hit_result_prompt_version_matches_template(repo_root):
    bundle = make_bundle("cached")
    prompts = []
    first = generator.generate(
        bundle, "mock-model", repo_root=repo_root, llm_backend=ok_backend(prompts)
    )
    assert_frozen_version(first, prompts)
    generator.commit_cache(first, repo_root=repo_root)

    second_prompts = []
    second = generator.generate(
        bundle, "mock-model", repo_root=repo_root, llm_backend=ok_backend(second_prompts)
    )
    assert field(second, "cache_hit") is True
    assert second_prompts == []
    assert_frozen_version(second, [])
    assert field(second, "prompt_version") == declared_version(prompts[0])


def test_refused_result_prompt_version_matches_template(repo_root):
    comp = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    comp.write_text(COMPONENT_MD.replace("sealed: false\n", "sealed: true\nsource_path: legacy/widget/\n"), encoding="utf-8")
    prompts = []
    result = generator.generate(
        make_bundle("refused"),
        "mock-model",
        repo_root=repo_root,
        llm_backend=ok_backend(prompts),
    )
    assert field(result, "refused") is not None
    assert prompts == []
    assert_frozen_version(result, [])