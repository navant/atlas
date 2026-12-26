"""install.py: the one-line installer. Offline checks only; the real install needs the network."""
import importlib.util
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("atlas_install", REPO / "install.py")
inst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inst)


def test_installs_the_pypi_release_by_default_and_main_on_request(monkeypatch):
    assert inst.SOURCE == "atlas-context"
    assert inst.MAIN_ZIP.endswith("/main.zip") and "git+" not in inst.MAIN_ZIP  # no git needed
    seen = []
    monkeypatch.setattr(inst, "install", lambda source: seen.append(source) or 0)
    monkeypatch.delenv("ATLAS_INSTALL_SOURCE", raising=False)
    assert inst.main([]) == 0 and inst.main(["--main"]) == 0
    assert seen == ["atlas-context", inst.MAIN_ZIP]


def test_old_python_is_refused_with_a_way_forward(monkeypatch, capsys):
    monkeypatch.setattr(sys, "version_info", (3, 9, 6))
    assert inst.main([]) == 1
    out = capsys.readouterr().out
    assert "3.10" in out and "uv" in out


def test_paths_stay_under_home(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    for var in ("APPDATA", "XDG_DATA_HOME"):
        monkeypatch.delenv(var, raising=False)
    assert tmp_path in inst.data_dir().parents
    assert tmp_path in inst.bin_dir().parents


def test_only_its_own_command_is_replaced(tmp_path):
    venv = tmp_path / "atlas-cli" / "venv"
    (venv / "bin").mkdir(parents=True)
    other = tmp_path / "other-atlas"
    other.write_text("#!/bin/sh\n")
    assert not inst.is_ours(other, venv)
    launcher = tmp_path / "copied-launcher"
    launcher.write_bytes(b"#!" + str(venv / "bin" / "python").encode() + b"\n")
    assert inst.is_ours(launcher, venv)
    if os.name != "nt":
        link = tmp_path / "atlas"
        link.symlink_to(venv / "bin" / "atlas")
        assert inst.is_ours(link, venv)


def test_on_path(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", os.pathsep.join(["/nowhere", str(tmp_path)]))
    assert inst.on_path(tmp_path)
    assert not inst.on_path(tmp_path / "sub")


def test_uninstall_with_nothing_installed_is_safe(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(inst, "data_dir", lambda: tmp_path / "atlas-cli")
    monkeypatch.setattr(inst, "bin_dir", lambda: tmp_path / "bin")
    assert inst.uninstall() == 0
    assert "memory folder was not touched" in capsys.readouterr().out


def test_uninstall_leaves_a_foreign_command(monkeypatch, tmp_path):
    monkeypatch.setattr(inst, "data_dir", lambda: tmp_path / "atlas-cli")
    monkeypatch.setattr(inst, "bin_dir", lambda: tmp_path / "bin")
    (tmp_path / "bin").mkdir()
    foreign = tmp_path / "bin" / ("atlas.exe" if os.name == "nt" else "atlas")
    foreign.write_text("installed by something else")
    inst.uninstall()
    assert foreign.exists()
