# hotdocs-criterion: sha256:62d2a3eff0de56136647f81821fe5fa96322e47712e0c529d972cb473473dce3
import re

import pytest

import test_author


NONCE_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    src = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('call\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(src)


def make_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        found = re.findall(NONCE_RE, prompt)
        n = found[-1] if found else "0" * 32
        text = (
            "-----BEGIN FILE " + n + "-----\n"
            "def test_placeholder():\n"
            "    assert True\n"
            "-----END FILE " + n + "-----"
        )
        return {"text": text, "model": model, "backend": "mock",
                "model_call_error": None}

    return backend


def make_bundle(component_id, criterion_id, covers):
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": "Given something\nWhen something happens\nThen a result",
        "requirement_text": "The component MUST do something.",
        "interface": "do_something() -> None",
        "glossary": "",
        "dependency_interfaces": {},
    }


def run_and_capture(tmp_path, monkeypatch, bundle):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls.log"
    plant_probe(repo_root, log_path)
    prompts = []
    result = test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root,
        llm_backend=make_backend(prompts),
    )
    assert prompts, "author_test made no model call"
    assert field(result, "model_call_error") is None
    return prompts


def test_hyphenated_component_id_names_module_with_underscores(tmp_path, monkeypatch):
    bundle = make_bundle("comp-foo-bar", "AC-FOO-BAR-001", "R-FOO-BAR-001")
    prompts = run_and_capture(tmp_path, monkeypatch, bundle)
    for prompt in prompts:
        assert re.search(r"import foo_bar(?!\w)", prompt), (
            "prompt does not state 'import foo_bar'"
        )
        assert "import comp_foo_bar" not in prompt
        assert "import comp_" not in prompt


def test_single_word_component_id_names_module(tmp_path, monkeypatch):
    bundle = make_bundle("comp-semver", "AC-SEMVER-001", "R-SEMVER-001")
    prompts = run_and_capture(tmp_path, monkeypatch, bundle)
    for prompt in prompts:
        assert re.search(r"import semver(?!\w)", prompt), (
            "prompt does not state 'import semver'"
        )
        assert "import comp_" not in prompt