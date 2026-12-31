# hotdocs-criterion: sha256:275a84a02f103a8be25584655f090ebe14ba2118dc83fe5be846ca11feeb8b83
import re
from pathlib import Path

import test_author


MARK = "TARGET-CODE-MARK"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = False\n"
        "        self.findings = [{'kind': 'undefined_name', 'severity': 'error', 'line': 1, 'message': \"undefined name 'x'\"}]\n"
        "        self.tests_run = 0\n"
        "        self.tests_reached = 0\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def _plant_target_code(repo_root):
    gen_dir = repo_root / "gen" / "widget-maker"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "widget_maker.py").write_text(
        "# " + MARK + "\n"
        "def make():\n"
        "    return " + repr(MARK) + "\n"
    )
    (gen_dir / ".provenance.json").write_text(
        "{\"note\": " + "\"" + MARK + "\"" + "}\n"
    )


def test_no_prompt_holds_target_gen_code(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    _plant_target_code(repo_root)
    log_path = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, log_path)

    bundle = {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget spec When make() is called Then a widget is returned",
        "requirement_text": "R-WIDGET-MAKER-001 make() MUST return a widget.",
        "interface": "make() -> Widget",
        "glossary": "",
        "dependency_interfaces": {},
    }
    for value in bundle.values():
        assert MARK not in str(value)

    prompts = []
    reply_body = (
        "import widget_maker\n"
        "\n"
        "\n"
        "def test_make():\n"
        "    assert widget_maker.make() is not None\n"
    )

    def mock_backend(*args, **kwargs):
        prompt = args[0]
        model = args[1]
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + reply_body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    result = test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=mock_backend
    )

    assert result is not None
    assert len(prompts) == 3, "expected the first prompt and two repair prompts, got %d" % len(prompts)
    for i, prompt in enumerate(prompts):
        assert MARK not in prompt, "prompt %d holds target gen/ code text" % i