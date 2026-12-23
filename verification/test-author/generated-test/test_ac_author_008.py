# hotdocs-criterion: sha256:1504179310c7865392d4ce2a436a4db2729b70c142017215b46fd9418dc527e4
import dataclasses
import json
import logging
import re
import uuid

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 - a widget MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def _write_probe_stand_in(repo_root, log_path):
    probe_dir = repo_root / "gen" / "test-probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    src = (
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
        "    with open(LOG, 'a') as f:\n"
        "        f.write('probe\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(src)


def _result_text(result):
    parts = [repr(result), str(result)]
    if dataclasses.is_dataclass(result) and not isinstance(result, type):
        parts.append(json.dumps(dataclasses.asdict(result), default=str))
    elif isinstance(result, dict):
        parts.append(json.dumps(result, default=str))
    for name in (
        "component_id",
        "criterion_id",
        "model",
        "seed",
        "prompt_version",
        "cache_hit",
        "file",
        "model_call_error",
        "repair_attempts",
        "probe_findings",
    ):
        try:
            parts.append(json.dumps(field(result, name), default=str))
        except (KeyError, AttributeError):
            pass
    return "\n".join(parts)


def test_api_key_never_appears_in_result_or_logs(tmp_path, monkeypatch, capsys, caplog):
    secret = "sk-ant-hotdocs-secret-" + uuid.uuid4().hex
    monkeypatch.setenv("ANTHROPIC_API_KEY", secret)
    monkeypatch.setenv("VAR_ANTHROPIC_API_KEY", secret)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.chdir(repo_root)

    probe_log = tmp_path / "probe_calls.log"
    _write_probe_stand_in(repo_root, probe_log)

    caplog.set_level(logging.DEBUG)

    test_body = "def test_widget():\n    assert True\n"

    def backend(prompt, model, **params):
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        text = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + test_body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    result = test_author.author_test(
        _bundle(), "mock", 0, repo_root=repo_root, llm_backend=backend
    )

    # Precondition: the call succeeded.
    assert field(result, "model_call_error") is None
    assert field(result, "file") is not None
    assert probe_log.is_file()

    # The returned TestAuthoringResult.
    assert secret not in _result_text(result)

    # Anything printed to stdout / stderr.
    captured = capsys.readouterr()
    assert secret not in captured.out
    assert secret not in captured.err

    # Anything sent through Python logging.
    assert secret not in caplog.text
    for record in caplog.records:
        assert secret not in record.getMessage()
        assert secret not in repr(record.__dict__)

    # Every file written under repo_root: the test file, call logs
    # (.hotdocs/calls/), provenance, anything else.
    secret_bytes = secret.encode("utf-8")
    scanned = 0
    for path in repo_root.rglob("*"):
        if path.is_file():
            scanned += 1
            data = path.read_bytes()
            assert secret_bytes not in data, str(path)
    assert scanned >= 1