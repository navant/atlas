"""Run Atlas from the skill folder without installing it: python atlas.py <command> ...

The same code is installed as the `atlas` command by `pip install .` at the repo root.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from atlas_cli.cli import main  # noqa: E402

sys.exit(main())
