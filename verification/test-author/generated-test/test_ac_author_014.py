# hotdocs-criterion: sha256:f615c7c1cb4c87e4c38af25c890db053a3950beb4c7e32907f6477dc55228b5d
import re
from pathlib import Path

import test_author


EXPECTED_LINE = (
    "- Every list-valued frontmatter field (`owners`, `depends_on`, "
    "`realizes`, `uses_var`) uses YAML flow style, such as "
    "`owners: [a, b]`, never block style (`- a` lines), which the "
    "frontmatter reader does not read as a list."
)


def _plant_probe_stand_in(repo_root, log_path):
    probe_dir = Path(repo_root) / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 The maker MUST make widgets.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def test_prompt_holds_flow_style_block(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, log_path)

    prompts = []
    file_body = "import widget_maker\n\n\ndef test_widget():\n    assert widget_maker.make_widget('a')\n"

    def mock_backend(*args, **kwargs):
        prompt = args[0]
        model = args[1] if len(args) > 1 else kwargs.get("model")
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        reply = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + file_body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    test_author.author_test(
        _bundle(), "mock", repo_root=repo_root, llm_backend=mock_backend
    )

    assert prompts, "the mock model was never called"
    assert EXPECTED_LINE in prompts[0].splitlines()