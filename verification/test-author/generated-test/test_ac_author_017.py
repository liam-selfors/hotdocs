# hotdocs-criterion: sha256:95422889b6adb467c4dc9152d482730c346b4641ec82d9b75ccb446a433700e0
import re
from pathlib import Path

import pytest

import test_author


EXPECTED_BODY = "def test_placeholder():\n    assert 1 + 1 == 2\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def body(content):
    first, _, rest = content.partition("\n")
    return rest if first.startswith("# hotdocs-criterion:") else content


def _write_probe_stand_in(repo_root, log_path):
    target = Path(repo_root) / "gen" / "test-probe" / "test_probe.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _deps(bundle):\n"
        "    if isinstance(bundle, dict):\n"
        "        value = bundle.get('dependency_interfaces')\n"
        "    else:\n"
        "        value = getattr(bundle, 'dependency_interfaces', None)\n"
        "    return value if value is not None else {}\n"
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
        "    deps = _deps(criterion_bundle)\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write('probe deps=' + str(len(deps)) + '\\n')\n"
        "    return _Report()\n"
    )
    target.write_text(source, encoding="utf-8")


def _make_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("model call\n")
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + EXPECTED_BODY
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


class ObjectBundleWithoutDependencies:
    def __init__(self):
        self.component_id = "comp-widget-maker"
        self.criterion_id = "AC-WIDGET-MAKER-001"
        self.covers = "R-WIDGET-MAKER-001"
        self.criterion_text = "Given a widget\nWhen made\nThen it exists"
        self.requirement_text = "R-WIDGET-MAKER-001 - widgets MUST be made."
        self.interface = "make_widget() -> dict"
        self.glossary = ""


def _dict_bundle_without_dependencies():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 - widgets MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
    }


def _run_and_check(bundle, tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)
    model_log = tmp_path / "model_calls.log"
    probe_log = tmp_path / "probe_calls.log"
    _write_probe_stand_in(repo_root, probe_log)

    result = test_author.author_test(
        bundle, "mock", 0, repo_root=repo_root, llm_backend=_make_backend(model_log)
    )

    assert field(result, "model_call_error") is None
    assert model_log.is_file()
    assert model_log.read_text(encoding="utf-8").count("model call\n") >= 1
    assert probe_log.is_file()
    probe_lines = probe_log.read_text(encoding="utf-8").splitlines()
    assert len(probe_lines) >= 1
    assert all(line == "probe deps=0" for line in probe_lines)

    file_value = field(result, "file")
    assert file_value is not None
    path = field(file_value, "path")
    content = field(file_value, "content")
    assert path == "verification/widget-maker/generated-test/test_ac_widget_maker_001.py"
    assert body(content) == EXPECTED_BODY
    written = repo_root / path
    assert written.is_file()
    assert written.read_text(encoding="utf-8") == content


def test_object_bundle_without_dependency_interfaces_attribute(tmp_path, monkeypatch):
    bundle = ObjectBundleWithoutDependencies()
    assert not hasattr(bundle, "dependency_interfaces")
    try:
        _run_and_check(bundle, tmp_path, monkeypatch)
    except AttributeError as exc:
        pytest.fail("author_test raised AttributeError: " + repr(exc))


def test_dict_bundle_without_dependency_interfaces_key(tmp_path, monkeypatch):
    bundle = _dict_bundle_without_dependencies()
    assert "dependency_interfaces" not in bundle
    try:
        _run_and_check(bundle, tmp_path, monkeypatch)
    except KeyError as exc:
        pytest.fail("author_test raised KeyError: " + repr(exc))