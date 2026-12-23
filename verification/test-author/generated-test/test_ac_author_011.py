# hotdocs-criterion: sha256:c8548c92774288ff425cfd0247ea99d78f66545ce68212e787123bb4d478a033
import re

import test_author


DEP_ID = "comp-zebra-quux"
DEP_INTERFACE = "zq_lookup(x: int, y: str) -> ZqResult"
FAKE_RULE = "a fake MUST return every field, never a bare list, string or number in its place"

BEGIN_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"

GOOD_TEST = "def test_ok():\n    assert True\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle(dependency_interfaces):
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 The widget maker MUST make widgets.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": dependency_interfaces,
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
        "def probe(test_source, criterion_bundle, module_name, *, timeout=60.0,\n"
        "          interpreter=None, assets=None, drivers=None, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def make_mock():
    prompts = []

    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(BEGIN_RE, prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + GOOD_TEST
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend, prompts


def run_scenario(tmp_path, monkeypatch, name, dependency_interfaces):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_dir = tmp_path / (name + "-logs")
    log_dir.mkdir()
    plant_probe_stand_in(repo_root, log_dir / "probe.log")
    monkeypatch.chdir(repo_root)
    backend, prompts = make_mock()
    result = test_author.author_test(
        make_bundle(dependency_interfaces),
        "mock",
        repo_root=repo_root,
        llm_backend=backend,
    )
    return result, prompts


def test_prompt_includes_dependency_interface_and_fake_rule(tmp_path, monkeypatch):
    result, prompts = run_scenario(
        tmp_path, monkeypatch, "with-deps", {DEP_ID: DEP_INTERFACE}
    )
    assert prompts, "the mock model was never called"
    first = prompts[0]
    assert DEP_ID in first
    assert DEP_INTERFACE in first
    assert FAKE_RULE in first


def test_empty_dependency_interfaces_adds_no_entry(tmp_path, monkeypatch):
    result, prompts = run_scenario(tmp_path, monkeypatch, "no-deps", {})
    assert field(result, "model_call_error") is None
    assert prompts, "the mock model was never called"
    assert DEP_ID not in prompts[0]