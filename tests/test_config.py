from pathlib import Path

import pytest

from atlas_cli import config
from atlas_cli.config import AtlasError


def test_local_dir_honors_atlas_home(atlas_env):
    assert config.local_dir() == atlas_env


def test_config_roundtrip():
    assert config.read_config() == {}
    config.write_config({"root": "x"})
    assert config.read_config() == {"root": "x"}


def test_get_root_not_set_up():
    with pytest.raises(AtlasError) as e:
        config.get_root()
    assert e.value.code == "not_set_up"


def test_get_root_returns_configured_root(root):
    config.write_config({"root": str(root)})
    assert config.get_root() == root


def test_workspaces_roundtrip_relative_and_absolute(root, tmp_path):
    (root / "self").mkdir()
    shared = tmp_path / "shared drive"
    items = [
        config.Workspace("alpha", "personal", root / "workspaces" / "alpha", "bot-alpha"),
        config.Workspace("beta", "personal", root / "workspaces" / "beta", "bot-beta"),
        config.Workspace("team-one", "team", shared, None),
    ]
    config.save_workspaces(root, items)
    assert config.load_workspaces(root) == items
    text = (root / "atlas.json").read_text(encoding="utf-8")
    assert "workspaces/alpha" in text
    assert str(shared).replace("\\", "\\\\") in text or shared.as_posix() in text


def test_load_workspaces_reads_backslash_relative_paths(root):
    (root / "atlas.json").write_text(
        '{"workspaces": [{"name": "alpha", "type": "personal", '
        '"path": "workspaces\\\\alpha", "bot": "bot-alpha"}]}',
        encoding="utf-8",
    )
    [ws] = config.load_workspaces(root)
    assert ws.path == root / "workspaces" / "alpha"


def test_load_workspaces_missing_file_is_empty(root):
    assert config.load_workspaces(root) == []


def test_resolve_target_default_self(root):
    t = config.resolve_target(root, None)
    assert (t.name, t.type, t.dir) == ("self", "self", root / "self")


def test_resolve_target_env_workspace(root, monkeypatch):
    (root / "self").mkdir()
    config.save_workspaces(root, [config.Workspace("alpha", "personal", root / "workspaces" / "alpha", None)])
    monkeypatch.setenv("ATLAS_WORKSPACE", "alpha")
    t = config.resolve_target(root, None)
    assert (t.name, t.type, t.dir) == ("alpha", "personal", root / "workspaces" / "alpha")


def test_resolve_target_unknown_lists_known_names(root):
    (root / "self").mkdir()
    config.save_workspaces(root, [config.Workspace("alpha", "personal", root / "workspaces" / "alpha", None)])
    with pytest.raises(AtlasError) as e:
        config.resolve_target(root, "nope")
    assert e.value.code == "workspace_not_found"
    assert "alpha" in e.value.message


def test_atlas_json_defaults_when_missing_or_broken(root):
    d = config.read_atlas(root)
    assert d["folders"] == ["Projects", "Areas", "Resources", "Archive", "AI-Toolkit"]
    assert d["limits"]["memory.md"] == 150 and d["workspaces"] == []
    (root / "atlas.json").write_text("{broken", encoding="utf-8")
    assert config.read_atlas(root)["folders"][0] == "Projects"


def test_save_workspaces_keeps_other_atlas_keys_and_settings(root):
    config.write_atlas(root, {"folders": ["Clients"], "workspaces": []})
    ws = config.Workspace("alpha", "personal", root / "workspaces" / "alpha", None, {"sensitive_words": ["pricing"]})
    config.save_workspaces(root, [ws])
    assert config.read_atlas(root)["folders"] == ["Clients"]
    assert config.load_workspaces(root) == [ws]
    assert config.settings_for(root / "workspaces" / "alpha", root)["sensitive_words"] == ["pricing"]


def test_settings_for_prefers_folder_workspace_json(root, tmp_path):
    team = tmp_path / "team"
    team.mkdir()
    (team / "workspace.json").write_text('{"sensitive_words": ["x"]}', encoding="utf-8")
    config.save_workspaces(root, [config.Workspace("team-one", "team", team, None, {"sensitive_words": ["y"]})])
    assert config.settings_for(team, root)["sensitive_words"] == ["x"]
    assert config.settings_for(root / "self", root) == {"sensitive_words": []}
