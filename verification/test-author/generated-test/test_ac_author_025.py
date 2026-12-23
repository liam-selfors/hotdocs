# hotdocs-criterion: sha256:5d228a292f8c5d8bbd7e3586f47a4c9d4551dda2b65e2b6fa3f4bbd24f825686
import re

import pytest

import test_author


NONCE_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings),\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def _make_backend(prompts, module):
    body = "import " + module + "\n\n\ndef test_x():\n    assert " + module + "\n"

    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(NONCE_RE, prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def _bundle(component_id, criterion_id, covers):
    return {
        "component_id": component_id,
        "criterion_id": criterion_id,
        "covers": covers,
        "criterion_text": "Given an input\nWhen the function runs\nThen it returns a value",
        "requirement_text": "The component MUST return a value.",
        "interface": "do_thing(x: str) -> str",
        "glossary": "",
        "dependency_interfaces": {},
    }


def _run(tmp_path, monkeypatch, component_id, criterion_id, covers, module):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    _plant_probe(repo_root, tmp_path / "probe_calls.log")
    prompts = []
    backend = _make_backend(prompts, module)
    test_author.author_test(
        _bundle(component_id, criterion_id, covers),
        "mock",
        0,
        repo_root=repo_root,
        llm_backend=backend,
    )
    assert prompts, "the mock model was never called"
    return prompts


def test_prompt_names_foo_bar_module_concretely(tmp_path, monkeypatch):
    prompts = _run(
        tmp_path, monkeypatch,
        "comp-foo-bar", "AC-FOO-BAR-001", "R-FOO-BAR-001", "foo_bar",
    )
    first = prompts[0]
    assert "import foo_bar" in first
    for prompt in prompts:
        assert "import foo_bar" in prompt
        assert "import comp_foo_bar" not in prompt


def test_prompt_names_semver_module_concretely(tmp_path, monkeypatch):
    prompts = _run(
        tmp_path, monkeypatch,
        "comp-semver", "AC-SEMVER-001", "R-SEMVER-001", "semver",
    )
    for prompt in prompts:
        assert "import semver" in prompt
        assert "import comp_semver" not in prompt