"""secret set|get|list|rm. Values never appear in output except for `secret get`."""
from __future__ import annotations

import getpass
import sys

from atlas_cli import secrets
from atlas_cli.cmds import ws_opt


def _read_value(a) -> str:
    if a.value is not None:
        return a.value
    if sys.stdin.isatty():
        return getpass.getpass("Secret value: ")
    data = sys.stdin.read()
    return data[:-1] if data.endswith("\n") else data


def register_admin(sub, common) -> None:
    sec = sub.add_parser("secret", help="store and read secrets (never written to Markdown)")
    ssub = sec.add_subparsers(dest="secret_cmd", required=True)

    s = ssub.add_parser("set", parents=[common], help="store a secret; value from --value or stdin")
    s.add_argument("name")
    ws_opt(s)
    s.add_argument("--value", help="the value. Avoid: it lands in shell history and the process list. Leave it out to be prompted, or pipe it on stdin")
    s.set_defaults(run=lambda a: _strip(secrets.set_secret(a.name, _read_value(a), ws=a.ws)))

    s = ssub.add_parser("get", parents=[common], help="print a secret value")
    s.add_argument("name")
    ws_opt(s)
    s.set_defaults(run=lambda a: secrets.get_secret(a.name, ws=a.ws))

    s = ssub.add_parser("list", parents=[common], help="list secret names")
    ws_opt(s)
    s.set_defaults(run=lambda a: secrets.list_secrets(ws=a.ws))

    s = ssub.add_parser("rm", parents=[common], help="delete a secret")
    s.add_argument("name")
    ws_opt(s)
    s.set_defaults(run=lambda a: secrets.rm_secret(a.name, ws=a.ws))

    s = ssub.add_parser("rekey", parents=[common], help="re-encrypt team secrets for the current members")
    ws_opt(s)
    s.set_defaults(run=lambda a: secrets.rekey(ws=a.ws))


def _strip(result: dict) -> dict:
    result.pop("value", None)
    return result
