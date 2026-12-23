# hotdocs-criterion: sha256:84086d623972a1ac86d7560ce597f99aacf215f74c4b00740077e7d7332d94aa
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
        "criterion_text": "Given a widget, When made, Then it exists.",
        "requirement_text": "R-WIDGET-MAKER-001 - make widgets.",
        "interface": "make_widget(name: str) -> dict",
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


def last_nonce(prompt):
    return re.findall(NONCE_RE, prompt)[-1]


def make_mock(replies_for_call):
    prompts = []

    def backend(prompt, model, **params):
        prompts.append(prompt)
        nonce = last_nonce(prompt)
        text = replies_for_call(len(prompts), nonce)
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend, prompts


def verification_files(repo_root):
    vdir = repo_root / "verification"
    if not vdir.exists():
        return []
    return [p for p in vdir.rglob("*") if p.is_file()]


def test_missing_markers_then_repaired(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo_repaired"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    plant_probe_stand_in(repo_root, tmp_path / "probe_log_repaired.txt")

    def replies(call_number, nonce):
        if call_number == 1:
            return "no markers here"
        return (
            "-----BEGIN FILE " + nonce + "-----\nimport x\n-----END FILE "
            + nonce + "-----"
        )

    backend, prompts = make_mock(replies)

    result = test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=backend
    )

    assert field(result, "model_call_error") is None
    assert field(result, "repair_attempts") == 1
    assert len(prompts) >= 2

    n1 = last_nonce(prompts[0])
    expected_line = (
        "Your reply held no BEGIN FILE / END FILE marker pair with the nonce "
        + n1 + "."
    )
    assert expected_line in prompts[1].splitlines()


def test_missing_markers_every_call(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo_failing"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    plant_probe_stand_in(repo_root, tmp_path / "probe_log_failing.txt")

    def replies(call_number, nonce):
        return "no markers here"

    backend, prompts = make_mock(replies)

    result = test_author.author_test(
        make_bundle(), "mock", repo_root=repo_root, llm_backend=backend
    )

    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "missing_file_markers"
    assert field(error, "message") == (
        "model reply held no matching BEGIN/END FILE markers; "
        "reply began: 'no markers here'"
    )
    assert field(result, "repair_attempts") == 2
    assert field(result, "file") is None
    assert verification_files(repo_root) == []