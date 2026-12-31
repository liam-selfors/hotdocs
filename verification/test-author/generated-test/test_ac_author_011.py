# hotdocs-criterion: sha256:7870e63b2d9704dcbebf1f805f1205c0ac94fdf7e693e0f1103509511ec2a2c0
import re
from pathlib import Path

import test_author


DEP_ID = "comp-zebra-quux"
DEP_INTERFACE = "zq_lookup(x: int, y: str) -> ZqResult"
FAKE_RULE_LINE = (
    "a fake MUST return every field, never a bare list, string or number in its place"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle(dependency_interfaces):
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 The maker MUST make a widget.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": dependency_interfaces,
    }


def plant_probe_stand_in(repo_root, log_path):
    probe_dir = Path(repo_root) / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\"ok\": self.ok, \"findings\": self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, \"a\") as handle:\n"
        "        handle.write(\"probe\\n\")\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


VALID_TEST_BODY = (
    "import widget_maker\n"
    "\n"
    "\n"
    "def test_widget():\n"
    "    assert widget_maker.make_widget(\"a\") is not None\n"
)


def make_mock(prompts):
    def backend(*args, **kwargs):
        prompt = args[0] if len(args) > 0 else kwargs.get("prompt")
        model = args[1] if len(args) > 1 else kwargs.get("model")
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + VALID_TEST_BODY
            + "\n-----END FILE " + nonce + "-----"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    return backend


def run_author(tmp_path, monkeypatch, dependency_interfaces):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls.log"
    plant_probe_stand_in(repo_root, log_path)
    prompts = []
    result = test_author.author_test(
        make_bundle(dependency_interfaces),
        "mock",
        repo_root=repo_root,
        llm_backend=make_mock(prompts),
    )
    return result, prompts


def test_dependency_interfaces_and_fake_rule_in_prompt(tmp_path, monkeypatch):
    result, prompts = run_author(tmp_path, monkeypatch, {DEP_ID: DEP_INTERFACE})
    assert len(prompts) >= 1
    first = prompts[0]
    assert DEP_ID in first
    assert DEP_INTERFACE in first
    assert FAKE_RULE_LINE in first


def test_empty_dependency_interfaces_adds_no_entry(tmp_path, monkeypatch):
    result, prompts = run_author(tmp_path, monkeypatch, {})
    assert field(result, "model_call_error") is None
    assert len(prompts) >= 1
    assert DEP_ID not in prompts[0]