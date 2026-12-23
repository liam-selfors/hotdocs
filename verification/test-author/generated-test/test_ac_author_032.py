# hotdocs-criterion: sha256:3c767a768d8de1113741c1062971250a628c8fa60a272562a9ec2cb6750586d0
import json
import re

import test_author


LOG_NAME = "probe_calls.log"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle(testing):
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget, When made, Then it exists.",
        "requirement_text": "R-WIDGET-MAKER-001 widgets MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": testing,
    }


def plant_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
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
        "            'findings': list(self.findings),\n"
        "            'tests_run': self.tests_run,\n"
        "            'tests_reached': self.tests_reached,\n"
        "        }\n"
        "\n"
        "\n"
        "GATE_VERSION = 'test-probe@1.6.0'\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    record = {'kwargs': kwargs}\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(record, default=repr) + '\\n')\n"
        "    return ProbeReport(True, [], 1, 1)\n"
    )
    (probe_dir / "test_probe.py").write_text(source, encoding="utf-8")


def mock_backend(prompt, model, **params):
    nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
    test_file = (
        "import test_author\n"
        "\n"
        "\n"
        "def test_widget():\n"
        "    assert test_author.make_widget() is not None\n"
    )
    text = (
        "-----BEGIN FILE " + nonce + "-----\n"
        + test_file
        + "\n-----END FILE " + nonce + "-----"
    )
    return {
        "text": text,
        "model": model,
        "backend": "mock",
        "model_call_error": None,
    }


def run_scenario(tmp_path, monkeypatch, name, testing):
    repo_root = tmp_path / name
    repo_root.mkdir()
    log_path = tmp_path / (name + "_" + LOG_NAME)
    plant_probe_stand_in(repo_root, log_path)
    monkeypatch.chdir(repo_root)

    result = test_author.author_test(
        make_bundle(testing), "mock", repo_root=repo_root, llm_backend=mock_backend
    )
    assert field(result, "model_call_error") is None

    assert log_path.is_file(), "test-probe stand-in was never called"
    lines = [
        line for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    return [json.loads(line) for line in lines]


def test_drivers_from_testing_driver_heading(tmp_path, monkeypatch):
    testing = "\n## Test driver: browser\n\nUse the browser fixture."
    calls = run_scenario(tmp_path, monkeypatch, "with_driver", testing)
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    assert "drivers" in kwargs
    assert kwargs["drivers"] == ["browser"]


def test_drivers_empty_when_testing_empty(tmp_path, monkeypatch):
    calls = run_scenario(tmp_path, monkeypatch, "no_driver", "")
    assert len(calls) == 1
    kwargs = calls[0]["kwargs"]
    assert "drivers" in kwargs
    assert kwargs["drivers"] == []