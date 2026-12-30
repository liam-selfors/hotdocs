# hotdocs-criterion: sha256:7f0911bd10151f2439f4dd701319bd627a93c31b7a9ffd75ebb5712668f85664
import re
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@pytest.fixture
def repo_root(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)
    root = tmp_path / "repo"
    adapter = root / "gen" / "kind-python" / "kind_python.py"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(PYTHON_ADAPTER, encoding="utf-8")
    return root


def make_bundle(hash_char="a", hint_code=None, spec="The widget maker makes widgets."):
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + hash_char * 64,
        "spec": spec,
        "interface": "VALUE: int",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": hint_code,
        "spec_bundle_parts": {},
        "indirect_code": {},
        "testing_hash": "",
    }


def make_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        reply = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "VALUE = 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def failing_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        raise ConnectionError("down")

    return backend


def assert_prompt_declares_version(prompt):
    assert ("PROMPT_VERSION: " + generator.PROMPT_VERSION) in prompt.split("\n")


def test_declared_prompt_version_is_v12():
    assert generator.PROMPT_VERSION == "v12"


@pytest.mark.parametrize(
    "bundle_kwargs, retry_feedback",
    [
        ({"hash_char": "a"}, None),
        ({"hash_char": "b", "spec": "A different spec entirely."}, ["R-WIDGET-001"]),
        ({"hash_char": "c", "hint_code": {"widget_maker.py": "VALUE = 0\n"}}, None),
    ],
)
def test_fresh_generation_records_frozen_prompt_version(repo_root, bundle_kwargs, retry_feedback):
    prompts = []
    result = generator.generate(
        make_bundle(**bundle_kwargs),
        "mock-model",
        retry_feedback,
        repo_root=repo_root,
        llm_backend=make_backend(prompts),
    )
    assert field(result, "cache_hit") is False
    assert field(result, "files")
    assert field(result, "prompt_version") == generator.PROMPT_VERSION
    assert field(result, "prompt_version") == "v12"
    assert len(prompts) == 1
    assert_prompt_declares_version(prompts[0])


def test_model_call_error_result_records_frozen_prompt_version(repo_root):
    prompts = []
    result = generator.generate(
        make_bundle(hash_char="d"),
        "mock-model",
        repo_root=repo_root,
        llm_backend=failing_backend(prompts),
    )
    error = field(result, "model_call_error")
    assert error is not None
    assert field(result, "prompt_version") == generator.PROMPT_VERSION
    assert len(prompts) >= 1
    for prompt in prompts:
        assert_prompt_declares_version(prompt)


def test_cache_hit_result_records_frozen_prompt_version(repo_root):
    bundle = make_bundle(hash_char="e")
    prompts = []
    first = generator.generate(
        bundle, "mock-model", repo_root=repo_root, llm_backend=make_backend(prompts)
    )
    assert field(first, "files")
    generator.commit_cache(first, repo_root=repo_root)

    second_prompts = []
    second = generator.generate(
        bundle, "mock-model", repo_root=repo_root, llm_backend=make_backend(second_prompts)
    )
    assert field(second, "cache_hit") is True
    assert second_prompts == []
    assert field(second, "prompt_version") == generator.PROMPT_VERSION
    assert field(second, "prompt_version") == "v12"