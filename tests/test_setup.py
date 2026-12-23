import json

import pytest

from atlas_cli import cli, commands, config, files
from atlas_cli.errors import AtlasError

WS_FIXED = ["AGENTS.md", "memory.md", "Archive/history.md", ".atlas"]


def test_setup_creates_self_layout_and_db(root, atlas_env):
    res = commands.setup(root)
    s = root / "self"
    for rel in ["AGENTS.md", "me.md", "memory.md", "CLAUDE.md", "Archive/history.md", ".atlas"]:
        assert (s / rel).exists(), rel
    assert (root / "atlas.json").exists() and not (s / "workspaces.json").exists()
    assert (atlas_env / "atlas.db").exists()
    assert not list(root.rglob("atlas.db"))
    assert res["ok"] and "nightly" not in res
    assert config.get_root() == root
    assert (s / "CLAUDE.md").read_text(encoding="utf-8").strip() == "See AGENTS.md."


def test_setup_with_workspaces_flag(root):
    res = commands.setup(root, ["alpha", "beta"])
    for name in ("alpha", "beta"):
        for rel in WS_FIXED:
            assert (root / "workspaces" / name / rel).exists(), (name, rel)
    assert [w.name for w in config.load_workspaces(root)] == ["alpha", "beta"]
    assert any(p.endswith("alpha/memory.md") for p in res["created"])


def test_setup_twice_keeps_user_edits(root):
    commands.setup(root, ["alpha"])
    me = root / "self" / "me.md"
    me.write_text("---\ntitle: me\n---\n- [fact] I edited this\n", encoding="utf-8")
    res = commands.setup(root, ["alpha"])
    assert "I edited this" in me.read_text(encoding="utf-8")
    assert "self/me.md" in res["skipped"]
    assert [w.name for w in config.load_workspaces(root)] == ["alpha"]


def test_setup_indexes_everything(root):
    commands.setup(root, ["alpha"])
    st = commands.status()
    assert st["db"]["exists"] and st["db"]["files"] >= 8


def test_add_personal_creates_five_fixed_items(root):
    commands.setup(root)
    res = commands.add("alpha", bot="bot-alpha")
    d = root / "workspaces" / "alpha"
    for rel in WS_FIXED:
        assert (d / rel).exists(), rel
    assert not (d / "workspace.json").exists()
    [cfg] = json.loads((root / "atlas.json").read_text(encoding="utf-8"))["workspaces"]
    assert cfg["type"] == "personal" and cfg["bot"] == "bot-alpha" and cfg["reads_self"] == ["me.md"]
    assert res["path"] == str(d)


def test_add_team_with_members_and_external_path(root, tmp_path):
    commands.setup(root)
    shared = tmp_path / "shared drive"
    commands.add("team-one", type="team", path=shared, members=["member-a", "member-b"])
    cfg = json.loads((shared / "workspace.json").read_text(encoding="utf-8"))
    assert cfg["type"] == "team" and [m["id"] for m in cfg["members"]] == ["member-a", "member-b"]
    assert cfg["dream_runner"] == ""
    [ws] = config.load_workspaces(root)
    assert ws.path == shared and ws.type == "team"


def test_add_registers_and_indexes(root):
    from atlas_cli import db
    commands.setup(root)
    commands.add("alpha")
    conn = db.connect()
    assert conn.execute("select count(*) from workspaces where name='alpha'").fetchone()[0] == 1
    assert conn.execute("select count(*) from files where workspace='alpha'").fetchone()[0] >= 2


@pytest.mark.parametrize("bad", ["Alpha", "-x", "a b", "", "a/b"])
def test_add_bad_name(root, bad):
    commands.setup(root)
    with pytest.raises(AtlasError) as e:
        commands.add(bad)
    assert e.value.code == "bad_name"


def test_add_duplicate(root):
    commands.setup(root)
    commands.add("alpha")
    with pytest.raises(AtlasError) as e:
        commands.add("alpha")
    assert e.value.code == "workspace_exists"


def test_status_before_setup_not_set_up():
    with pytest.raises(AtlasError) as e:
        commands.status()
    assert e.value.code == "not_set_up"


def test_status_lists_workspaces_and_counts(root):
    commands.setup(root, ["alpha"])
    files.append_line(root / "workspaces" / "alpha" / "memory.md", "- [fact] one")
    st = commands.status()
    [alpha] = st["workspaces"]
    assert alpha["name"] == "alpha" and alpha["memory_lines"] == 1 and alpha["missing"] == []
    assert st["self"]["missing"] == []


def test_status_reports_missing_fixed_file_without_crash(root):
    commands.setup(root, ["alpha"])
    (root / "workspaces" / "alpha" / "memory.md").unlink()
    st = commands.status()
    assert st["workspaces"][0]["missing"] == ["memory.md"]
    assert st["workspaces"][0]["memory_lines"] == 0


def test_status_reports_missing_workspace_folder(root):
    import shutil
    commands.setup(root, ["alpha"])
    shutil.rmtree(root / "workspaces" / "alpha")
    st = commands.status()
    assert st["workspaces"][0]["missing"] == ["<workspace folder>"]


def test_cli_setup_json_and_error_exit_codes(root, capsys):
    assert cli.main(["create", "--root", str(root), "--workspace", "alpha", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True and (root / "workspaces" / "alpha").exists()
    assert cli.main(["create", "alpha", "--json"]) == 1
    err = json.loads(capsys.readouterr().out)
    assert err == {"ok": False, "error": "workspace_exists", "message": err["message"]}
    assert cli.main(["admin", "status"]) == 0
    assert "alpha" in capsys.readouterr().out


def test_cli_create_makes_a_workspace_and_needs_a_name(root, capsys):
    assert cli.main(["create", "--root", str(root), "--json"]) == 0
    capsys.readouterr()
    assert cli.main(["create", "beta", "--json"]) == 0
    assert (root / "workspaces" / "beta" / "memory.md").exists()
    capsys.readouterr()
    assert cli.main(["create", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "bad_arguments"


# ---------------------------------------------------------------- atlas.json folders and note templates

def test_setup_creates_para_folders_from_atlas_json(root):
    commands.setup(root, ["alpha"])
    for base in (root / "self", root / "workspaces" / "alpha"):
        for d in ["Projects", "Areas", "Resources", "Archive", "Skills"]:
            assert (base / d).is_dir(), (base, d)


def test_new_workspace_uses_edited_folder_list(root):
    commands.setup(root)
    cfg = config.read_atlas(root)
    cfg["folders"] = ["Clients", "Archive"]
    config.write_atlas(root, cfg)
    commands.add("alpha")
    d = root / "workspaces" / "alpha"
    assert (d / "Clients").is_dir() and not (d / "Projects").exists()


def test_setup_writes_one_template_per_type(root):
    commands.setup(root)
    for kind in ("memory", "project", "area", "person"):
        assert (root / "templates" / f"{kind}.md").exists(), kind


def test_memory_md_comes_from_template_with_name_filled(root):
    commands.setup(root, ["alpha"])
    mem = (root / "workspaces" / "alpha" / "memory.md").read_text(encoding="utf-8")
    assert "title: Alpha" in mem and "{{" not in mem


def test_setup_again_keeps_user_edits_to_atlas_json_and_templates(root):
    commands.setup(root)
    cfg = config.read_atlas(root)
    cfg["folders"] = ["Mine"]
    config.write_atlas(root, cfg)
    (root / "templates" / "project.md").write_text("# mine\n", encoding="utf-8")
    commands.setup(root)
    assert config.read_atlas(root)["folders"] == ["Mine"]
    assert (root / "templates" / "project.md").read_text(encoding="utf-8") == "# mine\n"


def test_add_with_template_starts_new_file(root, capsys, monkeypatch):
    import io
    from atlas_cli import fileops
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    commands.setup(root, ["alpha"])
    (root / "templates" / "project.md").write_text("---\ntitle: {{title}}\ntype: project\n---\n## Goal\n", encoding="utf-8")
    fileops.add("Projects/website-redesign.md", "- [decision] Launch in May.", ws="alpha", template="project")
    text = (root / "workspaces" / "alpha" / "Projects" / "website-redesign.md").read_text(encoding="utf-8")
    assert text.startswith("---\ntitle: Website redesign\n") and text.endswith("- [decision] Launch in May.\n")
    fileops.add("Projects/website-redesign.md", "- [fact] More.", ws="alpha", template="project")
    assert (root / "workspaces" / "alpha" / "Projects" / "website-redesign.md").read_text(encoding="utf-8").count("## Goal") == 1
    assert cli.main(["add", "Projects/x.md", "--template", "person", "--ws", "alpha", "--json"]) == 0
    assert "type: person" in (root / "workspaces" / "alpha" / "Projects" / "x.md").read_text(encoding="utf-8")


def test_add_with_unknown_template_is_an_error(root):
    from atlas_cli import fileops
    commands.setup(root, ["alpha"])
    with pytest.raises(AtlasError) as e:
        fileops.add("a.md", "x", ws="alpha", template="nope")
    assert e.value.code == "bad_template"


def test_templates_folder_is_not_indexed(root):
    commands.setup(root)
    assert not any("templates" in h["file"] for h in commands.search("decisions", limit=50)["hits"])
