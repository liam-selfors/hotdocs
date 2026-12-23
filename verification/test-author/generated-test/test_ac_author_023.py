# hotdocs-criterion: sha256:4a2b61cdb9c9e566bc2ed267a1a87e647fd5c9664259820ce3ececfaa45dc368
import re

import test_author


PROBE_STANDIN = (
    "import json\n"
    "import os\n"
    "\n"
    "\n"
    "class ProbeReport:\n"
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
    "    log = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'probe_calls.log')\n"
    "    with open(log, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'module_name': module_name}) + '\\n')\n"
    "    return ProbeReport()\n"
)

GOOD_TEST = "def test_placeholder():\n    assert True\n"

MARKER_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"


def make_mock(prompts):
    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = re.findall(MARKER_RE, prompt)[-1]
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

    return backend


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists.",
        "requirement_text": "R-WIDGET-MAKER-001 - widgets MUST be made.",
        "interface": "make_widget(name: str) -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def test_prompt_holds_write_time_window_precision_block(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True)
    (probe_dir / "test_probe.py").write_text(PROBE_STANDIN, encoding="utf-8")
    monkeypatch.chdir(repo_root)

    prompts = []
    test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=make_mock(prompts)
    )

    assert len(prompts) >= 1
    first = prompts[0]
    assert "(`datetime.now(timezone.utc).replace(microsecond=0)`)" in first
    assert (
        "never comparing a timestamp truncated on write against "
        "microsecond-precision bounds."
    ) in first