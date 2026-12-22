"""Command modules. Each module defines register(sub, common); cli.py loads them all."""
import argparse


def ws_opt(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--ws", help="workspace name (default: ATLAS_WORKSPACE, else Self)")
