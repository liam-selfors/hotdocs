"""hotdocs_build_backend.py — the in-tree PEP 517 build backend (D404).

HAND-AUTHORED REPO TOOL (SPEC_GUIDELINES.md §1's `tools/` entry), not a
spec-driven component. `pyproject.toml` names it, so every standard way of
building this checkout gives a working tool:

- `pip install .`, `pip install git+https://…/hotdocs` and `python -m build`
  build the wheel and sdist from the package `tools/build_dist.py` stages
  (D358): the entry point plus the tool root at `hotdocs/_tool/`. The sdist
  carries that staged package, so a wheel built from it is complete too.
- `pip install -e .` builds the editable install exactly as before, from
  this checkout's own `pyproject.toml`: the entry point finds the tool root
  in the checkout, so `git pull` updates the tool.

Every hook delegates to setuptools; this module only chooses the directory
setuptools builds from.
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path

from setuptools import build_meta as _setuptools

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dist  # noqa: E402


@contextlib.contextmanager
def _in_stage():
    """Stage the package in a temporary directory and build from there."""
    previous = os.getcwd()
    with tempfile.TemporaryDirectory(prefix="hotdocs_build_") as tmp:
        stage_dir = build_dist.stage(Path(tmp))
        os.chdir(stage_dir)
        try:
            yield
        finally:
            os.chdir(previous)


def _absolute(directory: str) -> str:
    return str(Path(directory).resolve())


# Wheel and sdist: built from the staged package.

def get_requires_for_build_wheel(config_settings=None):
    with _in_stage():
        return _setuptools.get_requires_for_build_wheel(config_settings)


def get_requires_for_build_sdist(config_settings=None):
    with _in_stage():
        return _setuptools.get_requires_for_build_sdist(config_settings)


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    metadata_directory = _absolute(metadata_directory)
    with _in_stage():
        return _setuptools.prepare_metadata_for_build_wheel(metadata_directory, config_settings)


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    # Metadata prepared in an earlier stage names that stage's paths, so
    # setuptools writes it afresh in this one.
    wheel_directory = _absolute(wheel_directory)
    with _in_stage():
        return _setuptools.build_wheel(wheel_directory, config_settings)


def build_sdist(sdist_directory, config_settings=None):
    sdist_directory = _absolute(sdist_directory)
    with _in_stage():
        return _setuptools.build_sdist(sdist_directory, config_settings)


# Editable install: built from this checkout, unchanged.

get_requires_for_build_editable = _setuptools.get_requires_for_build_editable
prepare_metadata_for_build_editable = _setuptools.prepare_metadata_for_build_editable
build_editable = _setuptools.build_editable
