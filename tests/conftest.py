"""Shared fixtures for fcontext tests."""
import pytest
from pathlib import Path


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """Create a minimal workspace with .fcontext/ initialized."""
    from fcontext.init import init_workspace
    init_workspace(tmp_path, force=True)
    return tmp_path


@pytest.fixture
def empty_dir(tmp_path: Path) -> Path:
    """A bare temp directory (no .fcontext/)."""
    return tmp_path


@pytest.fixture(autouse=True)
def isolated_fcontext_home(tmp_path_factory, monkeypatch):
    """Keep user-level data (~/.fcontext) out of the real home directory."""
    home = tmp_path_factory.mktemp("fcontext-home")
    monkeypatch.setenv("FCONTEXT_HOME", str(home))
    return home
