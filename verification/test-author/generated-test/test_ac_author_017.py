# hotdocs-criterion: sha256:1d449ca5d07d54bd43b0a14117db2d8a531580dcea821675b3f394bceb6bcd76
import re
import types

import pytest

import test_author


CRITERION_ID = "AC-WIDGET-MAKER-001"
COMPONENT_ID = "comp-widget-maker"
EXPECTED_PATH = "verification/widget-maker/generated-test/test_ac_widget_maker_001.py"
MOCK_FILE = "def test_placeholder():\n    assert True"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


def plant_probe(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as fh:\n"
        "        fh.write('called\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def make_mock(call_log):
    def mock_backend(prompt, model, **params):
        call_log.append(1)
        n = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        reply = (
            "-----BEGIN FILE " + n + "-----\n"
            + MOCK_FILE
            + "\n-----END FILE " + n + "-----"
        )
        return {
            "text": reply,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return mock_backend


def base_fields():
    return {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 widgets MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
    }


def run_and_check(tmp_path, monkeypatch, bundle, forbidden_exc):
    repo_root = tmp_path
    repo_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(repo_root)
    probe_log = repo_root / "probe_calls.log"
    plant_probe(repo_root, probe_log)
    calls = []

    try:
        result = test_author.author_test(
            bundle, "mock", 0, repo_root=repo_root, llm_backend=make_mock(calls)
        )
    except forbidden_exc as exc:
        pytest.fail("author_test raised " + type(exc).__name__ + ": " + repr(exc))

    assert result is not None
    assert field(result, "model_call_error") is None
    assert len(calls) >= 1

    file_entry = field(result, "file")
    assert file_entry is not None
    path = field(file_entry, "path")
    content = field(file_entry, "content")
    assert path == EXPECTED_PATH
    assert body(content) == MOCK_FILE

    written = repo_root / path
    assert written.is_file()
    assert written.read_text() == content

    assert probe_log.is_file()
    assert len(probe_log.read_text().splitlines()) >= 1


def test_object_bundle_without_dependency_interfaces(tmp_path, monkeypatch):
    bundle = types.SimpleNamespace(**base_fields())
    assert not hasattr(bundle, "dependency_interfaces")
    run_and_check(tmp_path / "obj_repo", monkeypatch, bundle, AttributeError)


def test_dict_bundle_without_dependency_interfaces(tmp_path, monkeypatch):
    bundle = base_fields()
    assert "dependency_interfaces" not in bundle
    run_and_check(tmp_path / "dict_repo", monkeypatch, bundle, KeyError)