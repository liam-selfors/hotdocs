# hotdocs-criterion: sha256:3f876329dd5cae40fc84b312a4285b36b3b2f5fc82a7ad76bea019f42537c38e
import dataclasses
import json
import logging
import os
import re
import secrets

import test_author


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _as_plain(value):
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return dataclasses.asdict(value)
    if isinstance(value, dict):
        return value
    names = [
        "component_id", "criterion_id", "model", "seed", "prompt_version",
        "cache_hit", "file", "model_call_error", "repair_attempts",
        "probe_findings",
    ]
    return {n: field(value, n) for n in names}


def _plant_probe(repo_root, log_path):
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
        "    with open(" + repr(str(log_path)) + ", 'a') as handle:\n"
        "        handle.write('called\\n')\n"
        "    return _Report()\n"
    )
    (probe_dir / "test_probe.py").write_text(source)


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "criterion_id": "AC-WIDGET-MAKER-001",
        "covers": "R-WIDGET-MAKER-001",
        "criterion_text": "Given a widget\nWhen it is made\nThen it exists",
        "requirement_text": "R-WIDGET-MAKER-001 A widget MUST be made.",
        "interface": "make_widget() -> dict",
        "glossary": "",
        "dependency_interfaces": {},
    }


def _all_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            yield os.path.join(dirpath, name)


def test_api_key_never_appears_in_result_or_logs(tmp_path, monkeypatch, capsys, caplog):
    caplog.set_level(logging.DEBUG)

    api_key = "sk-ant-hotdocs-secret-" + secrets.token_hex(16)
    monkeypatch.setenv("ANTHROPIC_API_KEY", api_key)
    monkeypatch.setenv("VAR_ANTHROPIC_API_KEY", api_key)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    probe_log = tmp_path / "probe_calls.log"
    _plant_probe(repo_root, probe_log)
    monkeypatch.chdir(repo_root)

    test_body = "def test_widget():\n    assert True\n"
    prompts = []

    def mock_backend(*args, **kwargs):
        prompt = args[0]
        model = args[1]
        prompts.append(prompt)
        nonce = re.findall(r"-----BEGIN FILE ([0-9a-f]{32})-----", prompt)[-1]
        reply = (
            "-----BEGIN FILE " + nonce + "-----\n"
            + test_body
            + "\n-----END FILE " + nonce + "-----"
        )
        return {"text": reply, "model": model, "backend": "mock", "model_call_error": None}

    result = test_author.author_test(
        _bundle(), "mock", 0, repo_root=repo_root, llm_backend=mock_backend
    )

    # The call was successful.
    assert field(result, "model_call_error") is None
    assert field(result, "file") is not None
    assert prompts, "the mock model was never called"
    assert probe_log.is_file(), "the test-probe stand-in never ran"

    # The result, in every form it can be read.
    plain = _as_plain(result)
    serialized = json.dumps(plain, default=str, sort_keys=True)
    assert api_key not in serialized
    assert api_key not in repr(result)
    assert api_key not in str(result)
    assert field(result, "model") == "mock"

    # The written file's content as returned.
    file_value = field(result, "file")
    assert api_key not in field(file_value, "content")
    assert api_key not in field(file_value, "path")

    # Every file and path written anywhere under the test's temporary tree,
    # including llm-endpoint's call logs under .hotdocs/calls/.
    calls_dir = repo_root / ".hotdocs" / "calls"
    checked_any_log = False
    for path in _all_files(tmp_path):
        assert api_key not in path
        if os.path.isfile(path):
            with open(path, "rb") as handle:
                data = handle.read()
            assert api_key.encode("utf-8") not in data, path
            if str(path).startswith(str(calls_dir)):
                checked_any_log = True
    # Call logs, if any were written, have been inspected above.
    if calls_dir.exists():
        assert checked_any_log or not any(calls_dir.rglob("*"))

    # Anything printed or logged during the call.
    captured = capsys.readouterr()
    assert api_key not in captured.out
    assert api_key not in captured.err
    assert api_key not in caplog.text
    for record in caplog.records:
        assert api_key not in record.getMessage()