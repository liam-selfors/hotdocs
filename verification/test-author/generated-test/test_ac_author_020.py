# hotdocs-criterion: sha256:d149d6c52dc0ad5a0e44fd8f1e05744a4ea07cd569682620178051cb7eae2292
import json
import re

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class ProbeReport:\n"
        "    def __init__(self, ok, findings, tests_run=0, tests_reached=0):\n"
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
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'test_source': test_source, "
        "'module_name': module_name}) + '\\n')\n"
        "    finding = {'kind': 'undefined_name', 'severity': 'error', "
        "'line': 1, 'message': \"undefined name 'x'\"}\n"
        "    return ProbeReport(False, [finding], 0, 0)\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def test_ac_author_020_probe_receives_extracted_content_and_nothing_written(
    tmp_path, monkeypatch
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    log_path = tmp_path / "probe_calls.log"
    _write_probe_stand_in(repo_root, log_path)

    replies = []

    def mock_backend(prompt, model, **params):
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        n = len(replies) + 1
        content = (
            "import widget_maker\n"
            "\n"
            "\n"
            "def test_reply_" + str(n) + "():\n"
            "    assert widget_maker.make_widget() is not None\n"
        )
        replies.append(content)
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + content
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    bundle = {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget maker\nWhen make_widget() is called\nThen a widget is returned",
        "requirement_text": "R-WIDGET-MAKER-001 make_widget MUST return a widget.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }

    test_author.author_test(
        bundle, "mock", repo_root=repo_root, llm_backend=mock_backend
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

    target_dir = repo_root / "verification" / "widget-maker" / "generated-test"
    written = [p for p in target_dir.rglob("*") if p.is_file()] if target_dir.exists() else []
    assert written == []