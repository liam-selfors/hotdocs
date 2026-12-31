# hotdocs-criterion: sha256:b7b3d2896d23cc84cd56fda47b76adeceeb6151dff43c39e5d22bba97d02e0a4
import json
import re

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ERROR_FINDING = {
    "kind": "undefined_name",
    "severity": "error",
    "line": 1,
    "message": "undefined name 'x'",
}


def _plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "ERROR_FINDING = " + repr(ERROR_FINDING) + "\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "        self.tests_run = 0\n"
        "        self.tests_reached = 0\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': [dict(f) for f in self.findings]}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'module_name': module_name}) + '\\n')\n"
        "    return _Report(False, [dict(ERROR_FINDING)])\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def _plant_widget_maker(repo_root):
    gen_dir = repo_root / "gen" / "widget-maker"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / ".provenance.json").write_text(
        json.dumps({"model": "model-a"}), encoding="utf-8"
    )
    (gen_dir / "widget_maker.py").write_text(
        "def make_widget():\n    return 'widget'\n", encoding="utf-8"
    )


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": (
            "Given nothing\nWhen make_widget() is called\n"
            "Then it returns 'widget'"
        ),
        "requirement_text": "R-WIDGET-MAKER-001 make_widget MUST return 'widget'.",
        "interface": "make_widget() -> str",
        "glossary": "",
        "dependency_interfaces": {},
    }


REPLY_FILE = (
    "import widget_maker\n"
    "\n"
    "\n"
    "def test_make_widget():\n"
    "    assert widget_maker.make_widget() == 'widget'\n"
)


def test_model_argument_used_for_every_call_and_recorded(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    _plant_widget_maker(repo_root)
    probe_log = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, probe_log)

    seen_models = []

    def mock_backend(prompt, model, *args, **kwargs):
        seen_models.append(model)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + REPLY_FILE
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    result = test_author.author_test(
        _bundle(), "model-b", repo_root=repo_root, llm_backend=mock_backend
    )

    assert len(seen_models) == 3, seen_models
    assert all(m == "model-b" for m in seen_models), seen_models
    assert "model-a" not in seen_models
    assert field(result, "model") == "model-b"