# hotdocs-criterion: sha256:76bf575b9a1193699b2b4da26f4f8cf5441b846c0075ef884d996c757017f7c8
import re

import test_author


CRITERION_TEXT = (
    "Given a gizmo-alpha-7731 widget\n"
    "When make_widget is called\n"
    "Then the widget is returned polished-criterion-9a1f"
)
REQUIREMENT_TEXT = (
    "R-WIDGET-MAKER-001 - make_widget MUST return a polished widget "
    "requirement-marker-4c2e"
)
INTERFACE_TEXT = (
    "# Library\n\n"
    "make_widget(name: str) -> Widget  interface-marker-77b0\n"
)
GLOSSARY_TEXT = (
    "# Glossary\n\n"
    "- **Widget** - a glossary-marker-e5d3 thing that is made.\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plant_probe_stand_in(repo_root, log_path):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    src = (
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
        "        return {\n"
        "            'ok': self.ok,\n"
        "            'findings': list(self.findings),\n"
        "            'tests_run': self.tests_run,\n"
        "            'tests_reached': self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('probe called' + chr(10))\n"
        "    return _Report()\n"
    )
    (base / "test_probe.py").write_text(src, encoding="utf-8")


def make_recording_backend(recorded):
    def backend(prompt, model, **params):
        recorded.append(prompt)
        nonces = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)
        if nonces:
            n = nonces[-1]
            text = (
                "-----BEGIN FILE " + n + "-----\n"
                "def test_placeholder():\n"
                "    assert True\n"
                "-----END FILE " + n + "-----"
            )
        else:
            text = "def test_placeholder():\n    assert True\n"
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def test_prompt_contains_criterion_requirement_interface_and_glossary(
    tmp_path, monkeypatch
):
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
    }

    recorded = []
    backend = make_recording_backend(recorded)

    test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    assert recorded, "the mock model was never called"
    prompt = recorded[0]
    assert isinstance(prompt, str)

    assert CRITERION_TEXT in prompt
    assert REQUIREMENT_TEXT in prompt
    assert INTERFACE_TEXT.strip() in prompt
    assert GLOSSARY_TEXT.strip() in prompt