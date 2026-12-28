# hotdocs-criterion: sha256:a89ae550a669c48d1f3bb8c4766851cac4ad6c4f722b4446f71cac31dc263695
import os

import run_environment


def _make_recorder(log_path, name):
    def recorder(*args, **kwargs):
        with open(log_path, "a") as handle:
            handle.write(name + " " + repr(args) + " " + repr(kwargs) + "\n")
        return None

    return recorder


def test_kill_tree_never_signals_pid_one_or_less(tmp_path, monkeypatch):
    log_path = tmp_path / "signals.log"
    log_path.write_text("")

    real_kill = os.kill
    real_killpg = os.killpg

    kill_recorder = _make_recorder(log_path, "kill")
    killpg_recorder = _make_recorder(log_path, "killpg")

    monkeypatch.setattr(os, "kill", kill_recorder)
    monkeypatch.setattr(os, "killpg", killpg_recorder)

    # If the module bound the functions by name (from os import kill), replace those too.
    for attr in dir(run_environment):
        value = getattr(run_environment, attr, None)
        if value is real_kill:
            monkeypatch.setattr(run_environment, attr, kill_recorder)
        elif value is real_killpg:
            monkeypatch.setattr(run_environment, attr, killpg_recorder)

    for pid in (0, 1, -1):
        result = run_environment.kill_tree(pid)
        assert result is None

    recorded = log_path.read_text()
    assert recorded == "", "kill_tree signalled for a pid of 1 or less: " + recorded