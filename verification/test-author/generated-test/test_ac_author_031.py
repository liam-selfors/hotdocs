# hotdocs-criterion: sha256:e0201099e18b3dbf1c766a7578fc27955b47065ec0255bbb3a641c91871b16ae
import re

import test_author


TESTING_TEXT = "Write fixtures with write_fixture(repo_root)."

NONCE_PATTERN = "-" * 5 + "BEGIN FILE ([0-9a-f]{32})" + "-" * 5

REPLY_FILE = "def test_placeholder():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle(testing):
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 - A widget MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": testing,
    }


def plant_probe_stand_in(repo_root, log_path):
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
        "        return {\n"
        "            'ok': self.ok,\n"
        "            'findings': list(self.findings),\n"
        "            'tests_run': self.tests_run,\n"
        "            'tests_reached': self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def make_mock_backend(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(NONCE_PATTERN, prompt)[-1]
        begin = "-" * 5 + "BEGIN FILE " + nonce + "-" * 5
        end = "-" * 5 + "END FILE " + nonce + "-" * 5
        text = begin + "\n" + REPLY_FILE + "\n" + end
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def run_author(base, monkeypatch, testing):
    repo_root = base
    repo_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(repo_root)
    log_path = base.parent / (base.name + "-probe-calls.log")
    plant_probe_stand_in(repo_root, log_path)
    prompts = []
    backend = make_mock_backend(prompts)
    result = test_author.author_test(
        make_bundle(testing), "mock", repo_root=repo_root, llm_backend=backend
    )
    return result, prompts


def test_nonempty_testing_is_included_under_test_spec_heading(tmp_path, monkeypatch):
    result, prompts = run_author(tmp_path / "repo_with_testing", monkeypatch, TESTING_TEXT)

    assert field(result, "model_call_error") is None
    assert len(prompts) >= 1
    first = prompts[0]
    assert "## Test spec" in first.splitlines()
    assert TESTING_TEXT in first


def test_empty_testing_adds_no_test_spec_heading(tmp_path, monkeypatch):
    result, prompts = run_author(tmp_path / "repo_without_testing", monkeypatch, "")

    assert field(result, "model_call_error") is None
    assert len(prompts) >= 1
    first = prompts[0]
    assert "## Test spec" not in first