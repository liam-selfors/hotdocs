# hotdocs-criterion: sha256:c60b3b46a9debd8310e6143085e34a478a3c93a852bd60dcae00b51aaffb3e48
import json
import re

import test_author


BEGIN = "-----BEGIN " + "FILE "
END = "-----END " + "FILE "
MARK_TAIL = "-----"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TEST_BODY = (
    "import widget_maker\n"
    "\n"
    "\n"
    "def test_make():\n"
    "    assert widget_maker.make() is not None\n"
)


def make_backend():
    def backend(*args, **kwargs):
        prompt = args[0]
        model = args[1]
        nonce = re.findall(re.escape(BEGIN) + "([0-9a-f]{32})" + re.escape(MARK_TAIL), prompt)[-1]
        reply = BEGIN + nonce + MARK_TAIL + "\n" + TEST_BODY + "\n" + END + nonce + MARK_TAIL
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    return backend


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
        "        return {'ok': self.ok, 'findings': self.findings}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(kwargs, default=repr) + '\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def make_bundle(testing):
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget When make is called Then it returns one",
        "requirement_text": "R-WIDGET-MAKER-001 make MUST return a widget.",
        "interface": "make() -> Widget",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": testing,
    }


def run_and_read_calls(tmp_path, monkeypatch, name, testing):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_path = tmp_path / (name + "-probe-calls.log")
    plant_probe(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    result = test_author.author_test(
        make_bundle(testing), "mock", repo_root=repo_root, llm_backend=make_backend()
    )
    assert field(result, "model_call_error") is None

    assert log_path.is_file(), "the test-probe stand-in was never called"
    lines = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def test_drivers_from_testing_test_driver_heading(tmp_path, monkeypatch):
    testing = "\n## Test driver: browser\n\nUse the browser fixture."
    calls = run_and_read_calls(tmp_path, monkeypatch, "with_driver", testing)
    assert len(calls) == 1
    assert "drivers" in calls[0]
    assert calls[0]["drivers"] == ["browser"]


def test_drivers_empty_when_testing_empty(tmp_path, monkeypatch):
    calls = run_and_read_calls(tmp_path, monkeypatch, "no_driver", "")
    assert len(calls) == 1
    assert "drivers" in calls[0]
    assert calls[0]["drivers"] == []