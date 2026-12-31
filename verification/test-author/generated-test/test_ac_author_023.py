# hotdocs-criterion: sha256:d93cd24a8aa2fc57f21b49f0934120ffb11941c572062d5ecb49357d940569db
import re
from pathlib import Path

import test_author


EXPECTED_EXAMPLE = "(`datetime.now(timezone.utc).replace(microsecond=0)`)"
EXPECTED_RULE = (
    "never comparing a timestamp truncated on write against "
    "microsecond-precision bounds."
)

MARKER_PATTERN = "-----BEGIN " + "FILE ([0-9a-f]{32})-----"


def _plant_probe_stand_in(repo_root, log_path):
    base = repo_root / "gen" / "test-probe"
    base.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "\n"
        "    def to_dict(self):\n"
        "        return " + "{" + "'ok': self.ok, 'findings': self.findings" + "}" + "\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('called\\n')\n"
        "    return _Report(True, [])\n"
    )
    (base / "test_probe.py").write_text(source, encoding="utf-8")


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget, When made, Then it exists.",
        "requirement_text": "R-WIDGET-MAKER-001 The maker MUST make widgets.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def test_first_prompt_holds_write_time_window_precision_block(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    probe_log = tmp_path / "probe_calls.log"
    _plant_probe_stand_in(repo_root, probe_log)

    prompts = []

    def mock_backend(*args, **kwargs):
        prompt = args[0] if args else kwargs.get("prompt")
        model = args[1] if len(args) > 1 else kwargs.get("model")
        prompts.append(prompt)
        nonce = re.findall(MARKER_PATTERN, prompt)[-1]
        body = "def test_widget():\n    assert True\n"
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

    test_author.author_test(
        _bundle(), "mock", repo_root=repo_root, llm_backend=mock_backend
    )

    assert len(prompts) >= 1
    first = prompts[0]
    assert isinstance(first, str)
    assert EXPECTED_EXAMPLE in first
    assert EXPECTED_RULE in first