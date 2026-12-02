"""Shared fixtures for the Bay View Bulletin test suite.

Everything here runs offline: tests never touch the network, never post to Facebook, and never write to the
real content/ or docs/ folders. Scripts that write files are run inside temporary copies of the repo.
"""
import importlib.util
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Any in-process attempt to open a URL fails loudly instead of reaching the network."""
    def refuse(*args, **kwargs):
        raise RuntimeError("network access is disabled in tests")
    monkeypatch.setattr(urllib.request, "urlopen", refuse)


def load_script(name):
    """Import scripts/<name>.py as a module (it is not a package)."""
    spec = importlib.util.spec_from_file_location(f"bvb_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(args, cwd, timeout=300):
    return subprocess.run([PY, *map(str, args)], cwd=cwd, capture_output=True, text=True, timeout=timeout)


@pytest.fixture(scope="session")
def built_site(tmp_path_factory):
    """A temporary copy of the repo (code, content, static) with the site built into its docs/ folder."""
    tmp = tmp_path_factory.mktemp("site")
    shutil.copy(ROOT / "build.py", tmp / "build.py")
    ignore = shutil.ignore_patterns("__pycache__")
    for d in ("scripts", "content", "static"):
        shutil.copytree(ROOT / d, tmp / d, ignore=ignore)
    r = run([tmp / "build.py"], cwd=tmp)
    return tmp, r
