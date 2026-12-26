"""Install the atlas command. Needs Python 3.10 or newer, and nothing else: no git, no uv.

    macOS or Linux:
        curl -LsSf https://raw.githubusercontent.com/navant/atlas/main/install.py | python3 -
    Windows (PowerShell):
        (Invoke-WebRequest -Uri https://raw.githubusercontent.com/navant/atlas/main/install.py -UseBasicParsing).Content | py -

Atlas goes into its own virtual environment, and the `atlas` command is linked into
~/.local/bin (Windows: %APPDATA%\\Python\\Scripts). It installs the latest release from PyPI
(atlas-context); add --main for unreleased changes from GitHub. Run it again to update. To remove
it, add --uninstall (piped: `python3 - --uninstall`). Your memory folder is never touched.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE = "atlas-context"  # the latest release on PyPI
MAIN_ZIP = "https://github.com/navant/atlas/archive/refs/heads/main.zip"  # unreleased changes
WINDOWS = os.name == "nt"
NO_PYTHON_HINT = ("Or install with uv, which gets Python for you: "
                  "https://github.com/navant/atlas#way-2-do-it-yourself")


def data_dir() -> Path:
    """Where Atlas's own virtual environment lives (not your memory)."""
    if WINDOWS:
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "atlas-cli"


def bin_dir() -> Path:
    if WINDOWS:
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "Python" / "Scripts"
    return Path.home() / ".local" / "bin"


def venv_file(venv: Path, name: str) -> Path:
    return venv / ("Scripts" if WINDOWS else "bin") / (name + (".exe" if WINDOWS else ""))


def is_ours(link: Path, venv: Path) -> bool:
    """True when `link` is the atlas command this installer made (safe to replace or remove)."""
    if link.is_symlink():
        return str(Path(os.readlink(link))).startswith(str(venv))
    try:
        return str(venv).encode() in link.read_bytes()  # a copied Windows launcher names its venv
    except OSError:
        return False


def on_path(folder: Path) -> bool:
    parts = os.environ.get("PATH", "").split(os.pathsep)
    return any(p and os.path.normcase(os.path.abspath(p)) == os.path.normcase(str(folder)) for p in parts)


def install(source: str) -> int:
    venv = data_dir() / "venv"
    py = venv_file(venv, "python")
    if not py.exists():
        print(f"Creating {venv}")
        try:
            subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
        except subprocess.CalledProcessError:
            print("Could not create a virtual environment. On Debian or Ubuntu: sudo apt install python3-venv")
            print(NO_PYTHON_HINT)
            return 1
    print("Installing Atlas")
    pip = [str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
           "--upgrade", "--force-reinstall", source]
    if subprocess.run(pip).returncode != 0:
        print("Install failed. Check your internet connection and run the same command again.")
        return 1
    target = venv_file(venv, "atlas")
    bdir = bin_dir()
    bdir.mkdir(parents=True, exist_ok=True)
    link = bdir / target.name
    if link.exists() or link.is_symlink():
        if not is_ours(link, venv):
            print(f"Atlas is installed, but {link} already exists (another install?). Left it as it is.")
            print(f"Run Atlas as {target}, or remove {link} and run this again.")
            return 0
        link.unlink()
    if WINDOWS:
        shutil.copy2(target, link)
    else:
        link.symlink_to(target)
    version = subprocess.run([str(target), "--version"], capture_output=True, text=True).stdout.strip()
    print(f"Installed {version or 'atlas'}: {link}")
    if not on_path(bdir):
        print(f"\n{bdir} is not on your PATH yet. Add it, then open a new terminal:")
        if WINDOWS:
            print(f'    [Environment]::SetEnvironmentVariable("Path", "$env:Path;{bdir}", "User")')
        else:
            print(f'    echo \'export PATH="{bdir}:$PATH"\' >> ~/.{"zshrc" if "zsh" in os.environ.get("SHELL", "") else "bashrc"}')
    print('\nNext: open your AI tool and say "set up atlas", or run: atlas create --root <folder>')
    return 0


def uninstall() -> int:
    root = data_dir()
    link = bin_dir() / venv_file(root / "venv", "atlas").name
    if (link.exists() or link.is_symlink()) and is_ours(link, root / "venv"):
        link.unlink()
        print(f"Removed {link}")
    if root.exists():
        shutil.rmtree(root)
        print(f"Removed {root}")
    print("Atlas is uninstalled. Your memory folder was not touched.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install or remove the atlas command.")
    parser.add_argument("--uninstall", action="store_true", help="remove the atlas command")
    parser.add_argument("--main", action="store_true", help="install unreleased changes from GitHub main")
    parser.add_argument("--source", default=os.environ.get("ATLAS_INSTALL_SOURCE", SOURCE),
                        help="what to install: a package name, zip URL, wheel or local folder "
                             "(default: the latest release, atlas-context on PyPI)")
    args = parser.parse_args(argv)
    if args.main:
        args.source = MAIN_ZIP
    if sys.version_info < (3, 10):
        print(f"Atlas needs Python 3.10 or newer. This is Python {sys.version.split()[0]}.")
        print("Get a newer Python from https://www.python.org/downloads/ (macOS: brew install python).")
        print(NO_PYTHON_HINT)
        return 1
    return uninstall() if args.uninstall else install(args.source)


if __name__ == "__main__":
    sys.exit(main())
