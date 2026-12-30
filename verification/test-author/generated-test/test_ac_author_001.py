# hotdocs-criterion: sha256:eb794d05af66477eb014fc97530d6d29acc46b7bf4bd29ae939f4c46842a4ba1
import re

import test_author


CRITERION_TEXT = (
    "Given a widget blueprint {with braces} and 100% of its gears\n"
    "When make_widget is called with the blueprint\n"
    "Then the returned widget has exactly 7 gears, marker CRIT-7f3a91"
)

REQUIREMENT_TEXT = (
    "**R-WIDGET-MAKER-001** - Given a blueprint, make_widget MUST\n"
    "  return a widget whose gear count equals the blueprint's,\n"
    "  marker REQ-c4d2e8 {braces} 50%."
)

INTERFACE_TEXT = (
    "# Library\n"
    "\n"
    "```\n"
    "make_widget(blueprint: dict) -> Widget\n"
    "```\n"
    "\n"
    "`Widget` is {\"gears\": int}, marker IFACE-9b1e55."
)

GLOSSARY_TEXT = (
    "# Glossary\n"
    "\n"
    "- **Widget** - a thing with gears, marker GLOSS-a8d036.\n"
    "- **Blueprint** - the {plan} for 100% of a widget."
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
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
        "    with open(" + repr(str(log_path)) + ", 'a') as handle:\n"
        "        handle.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def make_recording_mock(prompts):
    def mock_backend(*args, **kwargs):
        if args:
            prompt = args[0]
        else:
            prompt = kwargs["prompt"]
        if len(args) > 1:
            model = args[1]
        else:
            model = kwargs.get("model", "mock")
        prompts.append(prompt)
        matches = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)
        nonce = matches[-1] if matches else "0" * 32
        reply = (
            "-----BEGIN FILE " + nonce + "-----\n"
            "import widget_maker\n"
            "\n"
            "\n"
            "def test_widget():\n"
            "    assert widget_maker.make_widget({'gears': 7})\n"
            "-----END FILE " + nonce + "-----"
        )
        return {
            "text": reply,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return mock_backend


def test_prompt_contains_criterion_requirement_interface_and_glossary(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    probe_log = tmp_path / "probe_calls.log"
    plant_probe_stand_in(repo_root, probe_log)

    bundle = {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": GLOSSARY_TEXT,
        "dependency_interfaces": {},
        "testing": "",
    }

    prompts = []
    mock_backend = make_recording_mock(prompts)

    result = test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root, llm_backend=mock_backend
    )

    assert result is not None
    assert len(prompts) >= 1, "the mock model was never called"

    prompt = prompts[0]
    assert isinstance(prompt, str)

    assert CRITERION_TEXT in prompt, "criterion text missing from the prompt, or not in one piece"
    assert REQUIREMENT_TEXT in prompt, "requirement text missing from the prompt, or not in one piece"
    assert INTERFACE_TEXT in prompt, "interface text missing from the prompt, or not in one piece"
    assert GLOSSARY_TEXT in prompt, "glossary text missing from the prompt, or not in one piece"