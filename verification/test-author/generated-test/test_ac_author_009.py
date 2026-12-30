# hotdocs-criterion: sha256:7af0d201e880eb2c9005518fb3db1d51bc005a088c38315f37dacf450c2452f6
import json
import re
from pathlib import Path

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


NONCE_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"

TEST_CODE = (
    "import widget_maker\n"
    "\n"
    "\n"
    "def test_make():\n"
    "    assert widget_maker.make() == 1\n"
)


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen make is called\nThen it returns 1",
        "requirement_text": "R-WIDGET-MAKER-001 make MUST return 1.",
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
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(test_source) + '\\n')\n"
        "    return _Report(True, [])\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def files_under_verification(repo_root):
    root = repo_root / "verification"
    if not root.exists():
        return []
    return [p for p in root.rglob("*") if p.is_file()]


def test_extracts_only_text_between_markers(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls.log"
    plant_probe(repo_root, log_path)

    def mock_backend(prompt, model, **params):
        nonce = re.findall(NONCE_RE, prompt)[-1]
        reply = (
            "Here is the test file you asked for.\n"
            "```python\n"
            "-----BEGIN FILE " + nonce + "-----\n"
            + TEST_CODE
            + "\n-----END FILE " + nonce + "-----\n"
            "```\n"
            "Let me know if you need anything else."
        )
        return {"text": reply, "model": model, "backend": "mock",
                "model_call_error": None}

    result = test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=mock_backend
    )

    assert field(result, "model_call_error") is None
    f = field(result, "file")
    assert f is not None
    content = field(f, "content")
    extracted = body(content)
    assert extracted == TEST_CODE
    assert "```" not in extracted
    assert "Here is the test file" not in extracted
    assert "Let me know" not in extracted
    assert "-----BEGIN FILE" not in extracted
    assert "-----END FILE" not in extracted

    path = field(f, "path")
    assert path == "verification/widget-maker/generated-test/test_ac_widget_maker_001.py"
    written = (repo_root / path).read_text()
    assert written == content
    assert body(written) == TEST_CODE

    calls = [json.loads(line) for line in log_path.read_text().splitlines() if line]
    assert calls
    assert calls[-1] == TEST_CODE


def test_reply_without_markers_is_rejected(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls.log"
    plant_probe(repo_root, log_path)

    reply = (
        "Sure! Here is the test:\n"
        "```python\n"
        + TEST_CODE
        + "```\n"
        "Hope this helps."
    )

    def mock_backend(prompt, model, **params):
        return {"text": reply, "model": model, "backend": "mock",
                "model_call_error": None}

    result = test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=mock_backend
    )

    assert field(result, "file") is None
    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "missing_file_markers"
    assert field(err, "message") == (
        "model reply held no matching BEGIN/END FILE markers; reply began: "
        + repr(reply[:200])
    )
    assert files_under_verification(repo_root) == []