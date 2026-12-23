# hotdocs-criterion: sha256:d9359b22de35583077d15d2fc07132b8a34dfaaac9e3dabdcafae535ccdfc7fe
import json
import re

import test_author


TEST_FILE = (
    "import widget_maker\n"
    "\n"
    "\n"
    "def test_widget():\n"
    "    assert widget_maker.make_widget(\"a\") == \"a\"\n"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget, When made, Then it is returned.",
        "requirement_text": "R-WIDGET-MAKER-001 make_widget MUST return its name.",
        "interface": "make_widget(name: str) -> str",
        "glossary": "",
        "dependency_interfaces": {},
    }


def _write_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True)
    source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self, ok, findings, tests_run, tests_reached):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "        self.tests_run = tests_run\n"
        "        self.tests_reached = tests_reached\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'ok': self.ok,\n"
        "            'findings': [dict(f) for f in self.findings],\n"
        "            'tests_run': self.tests_run,\n"
        "            'tests_reached': self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, *, timeout=60.0,\n"
        "          interpreter=None, assets=None, drivers=None, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'test_source': test_source,\n"
        "                             'module_name': module_name}) + '\\n')\n"
        "    return ProbeReport(\n"
        "        False,\n"
        "        [{'kind': 'test_bug', 'severity': 'error', 'line': 4,\n"
        "          'message': 'test_widget failed before reaching the code under test'}],\n"
        "        1,\n"
        "        0,\n"
        "    )\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def test_ac_author_020_probe_rejects_and_nothing_written(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "probe_calls.log"
    _write_probe_stand_in(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    replies = []

    def mock_backend(prompt, model, **params):
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        replies.append(TEST_FILE)
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + TEST_FILE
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

    assert replies, "the mock model was never called"

    assert log_path.is_file(), "the test-probe stand-in was never called"
    calls = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert calls, "the test-probe stand-in was never called"

    first = calls[0]
    assert first["module_name"] == "widget_maker"
    assert first["test_source"] == replies[0]
    for call in calls:
        assert call["module_name"] == "widget_maker"

    target_dir = repo_root / "verification" / "widget-maker" / "generated-test"
    assert not target_dir.exists() or not any(target_dir.iterdir())
    verification = repo_root / "verification"
    written = [p for p in verification.rglob("*") if p.is_file()] if verification.exists() else []
    assert written == []