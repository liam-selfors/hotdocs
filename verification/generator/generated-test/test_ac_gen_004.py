# hotdocs-criterion: sha256:2dded6cb86940fb587d0cfeedac8372d885e8c6206cd4068d7996cdbc1a74adc
import re
from pathlib import Path

import generator


PYTHON_ADAPTER = (
    "from pathlib import Path\n"
    "\n"
    "KIND = \"python\"\n"
    "\n"
    "\n"
    "def layout_errors(code_dir):\n"
    "    return [\"bad.py:1: SyntaxError: x\"] if (Path(code_dir) / \"bad.py\").exists() else []\n"
    "\n"
    "\n"
    "def provision(repo_root):\n"
    "    return {\"ok\": True, \"reason\": \"\", \"versions\": {\"python\": \"3.12\"}, \"lockfile_sha256\": None, \"interpreter\": \"/fake/python\"}\n"
)


class Bundle(dict):
    """A SpecBundle stand-in readable both as a mapping and by attribute."""

    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_bundle():
    return Bundle(
        component_id="comp-widget-maker",
        spec_bundle_hash="sha256:" + "ab" * 32,
        spec="# Widget Maker\n\nMakes widgets.",
        interface="# Library\n\nmake() -> int",
        constraints="None.",
        dependency_interfaces={},
        dependency_context={},
        dependency_usage={},
        vars={},
        glossary="",
        hint_code=None,
        spec_bundle_parts={},
    )


def make_backend(log_path):
    def backend(prompt, model, **params):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(model + "\n")
        nonce = re.search(r"-----BEGIN FILE ([0-9a-f]{32}):", prompt).group(1)
        text = (
            "-----BEGIN FILE " + nonce + ": widget_maker.py-----\n"
            "def make():\n"
            "    return 1\n"
            "-----END FILE " + nonce + "-----\n"
            "-----END REPLY " + nonce + "-----\n"
        )
        return {
            "text": text,
            "model": model,
            "backend": "mock",
            "model_call_error": None,
        }

    return backend


def test_ac_gen_004_model_identifier_passed_through(tmp_path, monkeypatch):
    monkeypatch.delenv("VAR_CACHE_STORE_URL", raising=False)

    repo_root = tmp_path / "repo"
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True)
    (adapter_dir / "kind_python.py").write_text(PYTHON_ADAPTER, encoding="utf-8")

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_a = log_dir / "calls_a.log"
    log_b = log_dir / "calls_b.log"

    bundle = make_bundle()
    model_a = "mock-model-alpha"
    model_b = "mock-model-beta"

    result_a = generator.generate(
        bundle, model_a, repo_root=repo_root, llm_backend=make_backend(log_a)
    )
    result_b = generator.generate(
        bundle, model_b, repo_root=repo_root, llm_backend=make_backend(log_b)
    )

    assert log_a.exists(), "mock model for the first call was never called"
    assert log_b.exists(), "mock model for the second call was never called"

    calls_a = log_a.read_text(encoding="utf-8").splitlines()
    calls_b = log_b.read_text(encoding="utf-8").splitlines()

    assert calls_a, "mock model for the first call recorded no call"
    assert calls_b, "mock model for the second call recorded no call"
    assert all(m == model_a for m in calls_a), calls_a
    assert all(m == model_b for m in calls_b), calls_b

    assert field(result_a, "cache_hit") is False
    assert field(result_b, "cache_hit") is False
    assert field(result_a, "model_call_error") is None
    assert field(result_b, "model_call_error") is None