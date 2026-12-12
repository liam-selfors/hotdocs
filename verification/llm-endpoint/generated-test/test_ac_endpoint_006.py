# hotdocs-criterion: sha256:83460a1735d3bb250837bc23158397fb47d57226660d5c80de0a356031a84497
import json
from pathlib import Path

import pytest

import llm_endpoint


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _record_files(calls_dir):
    if not calls_dir.is_dir():
        return []
    return sorted(p for p in calls_dir.rglob("*") if p.is_file())


def _timeout_backend(prompt, model, **params):
    return {
        "text": None,
        "model": model,
        "backend": "mock-timeout",
        "model_call_error": {"category": "timeout", "message": "backend timed out"},
    }


def _ok_backend(prompt, model, **params):
    return {
        "text": "hello",
        "model": model,
        "backend": "mock-ok",
        "model_call_error": None,
    }


def test_ac_endpoint_006_call_log_records_failure_and_success(tmp_path, monkeypatch):
    workdir = tmp_path / "work"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    calls_dir = workdir / ".hotdocs" / "calls"

    failed = llm_endpoint.complete(
        "prompt one", "anthropic:claude-sonnet-5", backend=_timeout_backend
    )
    # Record must exist before complete() returned.
    assert len(_record_files(calls_dir)) == 1
    failed_error = field(failed, "model_call_error")
    assert failed_error is not None
    assert field(failed_error, "category") == "timeout"

    ok = llm_endpoint.complete(
        "prompt two", "openai:gpt-6-astra", backend=_ok_backend
    )
    assert field(ok, "model_call_error") is None
    assert field(ok, "text") == "hello"

    files = _record_files(calls_dir)
    assert len(files) == 2

    records = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    timeout_records = [
        r for r in records
        if isinstance(r.get("model_call_error"), dict)
        and r["model_call_error"].get("category") == "timeout"
    ]
    ok_records = [r for r in records if r.get("model_call_error") is None]
    assert len(timeout_records) == 1
    assert len(ok_records) == 1

    for r in records:
        assert r.get("timestamp")
        assert "model" in r
        assert "backend" in r

    assert timeout_records[0]["model"] == "anthropic:claude-sonnet-5"
    assert ok_records[0]["model"] == "openai:gpt-6-astra"
    assert ok_records[0].get("text_present") is True
    # Transport-level log: never the response text itself.
    assert "hello" not in json.dumps(ok_records[0])

    duckdb = pytest.importorskip("duckdb")
    glob = str(calls_dir / "**" / "*").replace("'", "''")
    con = duckdb.connect()
    row = con.execute(
        "SELECT count(*), "
        "count(*) FILTER (WHERE model_call_error IS NULL), "
        "count(*) FILTER (WHERE model_call_error.category = 'timeout') "
        "FROM read_json('" + glob + "', union_by_name = true)"
    ).fetchone()
    assert row == (2, 1, 1)