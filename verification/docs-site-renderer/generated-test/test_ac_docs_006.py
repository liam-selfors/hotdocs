# hotdocs-criterion: sha256:a31b9672a546c2484a897149801c7960a0edb16440eab258abb4d371effd399b
"""AC-DOCS-006: a render run makes no network call and no model call.

Covers: R-DOCS-006 (MUST make no model calls - a pure rendering step).

A model call reaches a provider either over the network (anthropic, openai,
openai-compatible, gemini, ollama) or by starting a process (claude-cli).
The test runs a render with every socket connection, DNS lookup and
process start trapped and logged, then asserts the log is empty.
"""

import importlib
import json
import socket
import subprocess

import pytest

import docs_site_renderer


def _main():
    main = getattr(docs_site_renderer, "main", None)
    if main is None:
        main = importlib.import_module("docs_site_renderer.cli").main
    return main


def _graph():
    return {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "comp-foo": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {
                    "component.md": (
                        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\n"
                        "owners: [pipeline-team]\n---\n\n# Foo\n\n"
                        "See https://example.com/docs and "
                        "<img src=\"http://example.com/x.png\">.\n"
                    ),
                    "requirements/R-FOO-001.md": (
                        "# R-FOO-001\n\n**R-FOO-001** - MUST foo.\n"
                    ),
                },
            },
            "comp-bar": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "unknown",
                "sealed": True,
                "pinned_overrides": [],
                "owners": [],
                "documents": {},
            },
            "VAR-FOO-URL": {"type": "var"},
        },
        "edges": [
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
            {"from": "comp-foo", "to": "VAR-FOO-URL", "kind": "uses_var"},
            {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }


@pytest.fixture
def trapped(monkeypatch):
    calls = []

    def trap(name):
        def _blocked(*args, **kwargs):
            calls.append(name + " " + repr(args[:3]))
            raise OSError("network/process access blocked by test: " + name)
        return _blocked

    monkeypatch.setattr(socket.socket, "connect", trap("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", trap("socket.connect_ex"))
    monkeypatch.setattr(socket.socket, "sendto", trap("socket.sendto"))
    monkeypatch.setattr(socket, "create_connection", trap("socket.create_connection"))
    monkeypatch.setattr(socket, "getaddrinfo", trap("socket.getaddrinfo"))
    monkeypatch.setattr(socket, "gethostbyname", trap("socket.gethostbyname"))
    monkeypatch.setattr(subprocess.Popen, "__init__", trap("subprocess.Popen"))
    return calls


def test_ac_docs_006_render_run_makes_no_network_or_model_call(tmp_path, monkeypatch, trapped):
    repo_root = tmp_path / "repo"
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(_graph(), sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    out_dir = tmp_path / "site"
    monkeypatch.chdir(tmp_path)

    code = _main()(["--repo-root", str(repo_root), "--out", str(out_dir)])

    assert trapped == [], "render run attempted network/model access: " + repr(trapped)
    assert code == 0
    assert (out_dir / "index.html").is_file()