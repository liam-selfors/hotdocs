# hotdocs-criterion: sha256:e48126dd979da99b35f9cc6a690d6f227ed89888b8155909ec46aabd8a837d8d
import re

import test_author


TESTING_TEXT = "Write fixtures with write_fixture(repo_root)."

REPLY_BODY = "def test_placeholder():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_probe(repo_root, log_path):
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
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('called\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def make_mock(prompts):
    def backend(prompt, model, *args, **kwargs):
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + REPLY_BODY
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def make_bundle(testing):
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 - A widget MUST be made.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": testing,
    }


def run_scenario(tmp_path, monkeypatch, name, testing):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_path = tmp_path / (name + "-probe.log")
    plant_probe(repo_root, log_path)
    monkeypatch.chdir(repo_root)
    prompts = []
    result = test_author.author_test(
        make_bundle(testing),
        "mock",
        repo_root=repo_root,
        llm_backend=make_mock(prompts),
    )
    return result, prompts


def test_nonempty_testing_is_included_under_test_spec_heading(tmp_path, monkeypatch):
    result, prompts = run_scenario(tmp_path, monkeypatch, "with-testing", TESTING_TEXT)
    assert field(result, "model_call_error") is None
    assert prompts, "the mock model was never called"
    first = prompts[0]
    assert "## Test spec" in first.splitlines()
    assert TESTING_TEXT in first


def test_empty_testing_adds_no_test_spec_heading(tmp_path, monkeypatch):
    result, prompts = run_scenario(tmp_path, monkeypatch, "without-testing", "")
    assert field(result, "model_call_error") is None
    assert prompts, "the mock model was never called"
    first = prompts[0]
    assert "## Test spec" not in first