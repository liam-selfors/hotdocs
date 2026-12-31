# hotdocs-criterion: sha256:0dde3096083de4b9293f67fe837f55a846c5f38cb85fbb14dc51de96c044ea03
import re

import test_author


NONCE_RE = r"-----BEGIN FILE ([0-9a-f]{32})-----"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget When made Then it exists",
        "requirement_text": "R-WIDGET-MAKER-001 widgets are made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def plant_probe(repo_root):
    log_path = repo_root / "probe_calls.log"
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    src = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "        self.tests_run = 1\n"
        "        self.tests_reached = 1\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings),\n"
        "                'tests_run': self.tests_run, 'tests_reached': self.tests_reached}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write('call\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(src, encoding="utf-8")
    return log_path


def nonce_of(prompt):
    return re.findall(NONCE_RE, prompt)[-1]


def make_mock(replies_fn, prompts):
    def mock(prompt, model, **params):
        prompts.append(prompt)
        n = nonce_of(prompt)
        text = replies_fn(len(prompts), n)
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return mock


def files_under(path):
    if not path.exists():
        return []
    return [p for p in path.rglob("*") if p.is_file()]


def test_missing_markers_repaired_once(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    plant_probe(repo_root)

    prompts = []

    def replies(call_no, n):
        if call_no == 1:
            return "no markers here"
        return "-----BEGIN FILE " + n + "-----\nimport x\n-----END FILE " + n + "-----"

    mock = make_mock(replies, prompts)

    result = test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=mock
    )

    assert field(result, "model_call_error") is None
    assert field(result, "repair_attempts") == 1
    assert len(prompts) >= 2

    n1 = nonce_of(prompts[0])
    expected_line = (
        "Your reply held no BEGIN FILE / END FILE marker pair with the nonce "
        + n1
        + "."
    )
    assert expected_line in prompts[1].splitlines()


def test_missing_markers_every_call_gives_error(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    plant_probe(repo_root)

    prompts = []

    def replies(call_no, n):
        return "no markers here"

    mock = make_mock(replies, prompts)

    result = test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=mock
    )

    err = field(result, "model_call_error")
    assert err is not None
    assert field(err, "category") == "missing_file_markers"
    assert field(err, "message") == (
        "model reply held no matching BEGIN/END FILE markers; reply began: "
        "'no markers here'"
    )
    assert field(result, "repair_attempts") == 2
    assert field(result, "file") is None
    assert files_under(repo_root / "verification") == []