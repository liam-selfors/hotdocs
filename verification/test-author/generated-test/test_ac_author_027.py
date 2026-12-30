# hotdocs-criterion: sha256:b8cc1958e3ec850402e2c66fd2cc934f67566578211a36ebc922bb75253516ff
import re

import test_author


FINDING = {
    "kind": "undefined_name",
    "severity": "error",
    "line": 3,
    "message": "undefined name 'x'",
}

NONCE_RE = re.compile(r"-----BEGIN FILE ([0-9a-f]{32})-----")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 -- a widget MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "FINDING = " + repr(FINDING) + "\n"
        "GOOD = " + repr("GOOD") + "\n"
        "\n"
        "\n"
        "class _Report:\n"
        "    def __init__(self, ok, findings):\n"
        "        self.ok = ok\n"
        "        self.findings = findings\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': [dict(f) for f in self.findings]}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(test_source) + '\\n')\n"
        "    if test_source == GOOD:\n"
        "        return _Report(True, [])\n"
        "    return _Report(False, [dict(FINDING)])\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def make_mock(replies, prompts):
    remaining = list(replies)

    def backend(prompt, model, *args, **kwargs):
        prompts.append(prompt)
        nonce = NONCE_RE.findall(prompt)[-1]
        reply_body = remaining.pop(0)
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + reply_body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def files_under_verification(repo_root):
    vdir = repo_root / "verification"
    if not vdir.exists():
        return []
    return [p for p in vdir.rglob("*") if p.is_file()]


def test_repair_reaches_passing_test_on_second_repair(tmp_path, monkeypatch):
    repo_root = tmp_path / "scenario1"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls_1.log"
    plant_probe_stand_in(repo_root, log_path)

    prompts = []
    backend = make_mock(["BAD1", "BAD2", "GOOD"], prompts)

    result = test_author.author_test(
        make_bundle(), "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    assert len(prompts) == 3
    second = prompts[1]
    assert "BAD1" in second
    assert "undefined_name (line 3): undefined name 'x'" in second

    assert field(result, "model_call_error") is None
    assert field(result, "repair_attempts") == 2
    assert list(field(result, "probe_findings")) == []

    file = field(result, "file")
    assert file is not None
    path = field(file, "path")
    content = field(file, "content")
    assert body(content) == "GOOD"

    written = repo_root / path
    assert written.is_file()
    written_text = written.read_text(encoding="utf-8")
    first, sep, rest = written_text.partition("\n")
    assert sep == "\n"
    assert first.startswith("# hotdocs-criterion:")
    assert rest == "GOOD"


def test_repair_exhausted_reports_test_probe_failed(tmp_path, monkeypatch):
    repo_root = tmp_path / "scenario2"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    log_path = tmp_path / "probe_calls_2.log"
    plant_probe_stand_in(repo_root, log_path)

    prompts = []
    backend = make_mock(["BAD1", "BAD2", "BAD3"], prompts)

    result = test_author.author_test(
        make_bundle(), "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    assert len(prompts) == 3

    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "test_probe_failed"

    assert field(result, "file") is None
    assert field(result, "repair_attempts") == 2

    findings = [dict(f) for f in field(result, "probe_findings")]
    assert findings == [FINDING]

    assert files_under_verification(repo_root) == []