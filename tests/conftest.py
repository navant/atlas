import pytest


@pytest.fixture(autouse=True)
def atlas_env(tmp_path, monkeypatch):
    home = tmp_path / "atlas_home"
    monkeypatch.setenv("ATLAS_HOME", str(home))
    monkeypatch.setenv("ATLAS_TODAY", "2026-12-22")
    monkeypatch.delenv("ATLAS_WORKSPACE", raising=False)
    return home


@pytest.fixture
def root(tmp_path):
    """A synced root whose name has a space and a non-ASCII character."""
    r = tmp_path / "my atlas \u00fc"
    r.mkdir()
    return r
