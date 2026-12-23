# hotdocs-criterion: sha256:131c6e31de350b7c4bfae2998cf329f889094cadba0cf8523e0ae84d78ea6b70
import re
from pathlib import Path

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


NONCE_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"

EXPECTED_PATH = "verification/widget-maker/generated-test/test_ac_widget_maker_001.py"


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen make is called\nThen it returns 1",
        "requirement_text": "R-WIDGET-MAKER-001 make() MUST return 1.",
        "interface": "make() -> int",
        "glossary": "",
        "dependency_interfaces": {},
    }


def plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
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
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(test_source) + '\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def read_probe_log(log_path):
    import json

    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def files_under(path):
    if not path.exists():
        return []
    return [p for p in path.rglob("*") if p.is_file()]


def test_extracts_only_text_between_markers(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo_fenced"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls_fenced.log"
    plant_probe(repo_root, log_path)

    code = (
        "import widget_maker\n"
        "\n"
        "\n"
        "def test_make():\n"
        "    assert widget_maker.make() == 1\n"
    )

    def backend(prompt, model, **params):
        nonce = re.findall(NONCE_RE, prompt)[-1]
        text = (
            "Here is the test file you asked for.\n"
            "```python\n"
            "-----BEGIN FILE " + nonce + "-----\n"
            + code
            + "\n-----END FILE " + nonce + "-----\n"
            "```\n"
            "Let me know if you need anything else.\n"
        )
        return {"text": text, "model": model, "backend": "mock", "model_call_error": None}

    result = test_author.author_test(
        make_bundle(), "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    assert field(result, "model_call_error") is None
    file = field(result, "file")
    assert file is not None
    assert file["path"] == EXPECTED_PATH
    content = file["content"]
    assert body(content) == code
    for unwanted in ("```", "Here is the test file", "Let me know", "-----BEGIN FILE", "-----END FILE"):
        assert unwanted not in content

    probed = read_probe_log(log_path)
    assert probed, "test-probe stand-in was never called"
    assert probed[-1] == code

    written = repo_root / EXPECTED_PATH
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == content


def test_reply_without_markers_is_rejected(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo_nomarkers"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls_nomarkers.log"
    plant_probe(repo_root, log_path)

    reply = (
        "Sure! Here is the test:\n"
        "```python\n"
        "import widget_maker\n"
        "\n"
        "\n"
        "def test_make():\n"
        "    assert widget_maker.make() == 1\n"
        "```\n"
        "Hope that helps.\n"
    )

    def backend(prompt, model, **params):
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = test_author.author_test(
        make_bundle(), "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    assert field(result, "file") is None
    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "missing_file_markers"
    assert field(error, "message") == (
        "model reply held no matching BEGIN/END FILE markers; reply began: "
        + repr(reply[:200])
    )

    assert files_under(repo_root / "verification") == []
    assert not (repo_root / "verification" / "widget-maker" / "generated-test").exists() or \
        files_under(repo_root / "verification" / "widget-maker" / "generated-test") == []