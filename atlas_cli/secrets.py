"""Secret storage. Personal scopes use the OS keychain, team scopes use age files.

Values are only ever returned by get_secret. Nothing here logs or prints a value, and
error messages never contain one.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

from pathlib import Path

from atlas_cli import config
from atlas_cli.errors import AtlasError

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
SERVICE = "atlas"
INDEX = "__index__"
MAX_BLOB = 2560  # Windows Credential Manager limit, in bytes

_MEMORY: dict[tuple[str, str], str] = {}  # test-only backend, reset by the memory_secrets fixture


# ---------------------------------------------------------------- backends

class MemoryBackend:
    def put(self, scope, name, value):
        _MEMORY[(scope, name)] = value

    def get(self, scope, name):
        return _MEMORY.get((scope, name))

    def delete(self, scope, name):
        return _MEMORY.pop((scope, name), None) is not None

    def names(self, scope):
        return sorted(n for s, n in _MEMORY if s == scope)


class WindowsBackend:
    """Windows Credential Manager through ctypes. Target is atlas/<scope>/<name>, blob is UTF-8."""

    CRED_TYPE_GENERIC = 1
    CRED_PERSIST_LOCAL_MACHINE = 2
    ERROR_NOT_FOUND = 1168

    def __init__(self):
        self._api = None

    def _load(self):
        if self._api:
            return self._api
        import ctypes
        from ctypes import wintypes

        class FILETIME(ctypes.Structure):
            _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]

        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
                        ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
                        ("LastWritten", FILETIME), ("CredentialBlobSize", wintypes.DWORD),
                        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wintypes.DWORD),
                        ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]

        PCRED = ctypes.POINTER(CREDENTIAL)
        adv = ctypes.WinDLL("advapi32", use_last_error=True)
        adv.CredWriteW.argtypes = [PCRED, wintypes.DWORD]
        adv.CredWriteW.restype = wintypes.BOOL
        adv.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(PCRED)]
        adv.CredReadW.restype = wintypes.BOOL
        adv.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        adv.CredDeleteW.restype = wintypes.BOOL
        adv.CredEnumerateW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                       ctypes.POINTER(ctypes.POINTER(PCRED))]
        adv.CredEnumerateW.restype = wintypes.BOOL
        adv.CredFree.argtypes = [ctypes.c_void_p]
        adv.CredFree.restype = None
        self._api = (ctypes, adv, CREDENTIAL, PCRED, wintypes)
        return self._api

    @staticmethod
    def _target(scope, name):
        return f"{SERVICE}/{scope}/{name}"

    def put(self, scope, name, value):
        blob = value.encode("utf-8")
        if len(blob) > MAX_BLOB:
            raise AtlasError("secret_too_large",
                             f"This secret is {len(blob)} bytes. Windows Credential Manager allows {MAX_BLOB}.")
        ctypes, adv, CREDENTIAL, PCRED, _w = self._load()
        buf = (ctypes.c_ubyte * max(len(blob), 1)).from_buffer_copy(blob or b"\0")
        cred = CREDENTIAL()
        cred.Type = self.CRED_TYPE_GENERIC
        cred.TargetName = self._target(scope, name)
        cred.CredentialBlobSize = len(blob)
        cred.CredentialBlob = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
        cred.Persist = self.CRED_PERSIST_LOCAL_MACHINE
        cred.UserName = SERVICE
        if not adv.CredWriteW(ctypes.byref(cred), 0):
            raise AtlasError("keychain_error", f"Windows Credential Manager refused the write (error {ctypes.get_last_error()}).")

    def get(self, scope, name):
        ctypes, adv, CREDENTIAL, PCRED, _w = self._load()
        p = PCRED()
        if not adv.CredReadW(self._target(scope, name), self.CRED_TYPE_GENERIC, 0, ctypes.byref(p)):
            if ctypes.get_last_error() == self.ERROR_NOT_FOUND:
                return None
            raise AtlasError("keychain_error", f"Windows Credential Manager read failed (error {ctypes.get_last_error()}).")
        try:
            c = p.contents
            return ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-8")
        finally:
            adv.CredFree(p)

    def delete(self, scope, name):
        ctypes, adv, *_ = self._load()
        if adv.CredDeleteW(self._target(scope, name), self.CRED_TYPE_GENERIC, 0):
            return True
        if ctypes.get_last_error() == self.ERROR_NOT_FOUND:
            return False
        raise AtlasError("keychain_error", f"Windows Credential Manager delete failed (error {ctypes.get_last_error()}).")

    def names(self, scope):
        ctypes, adv, CREDENTIAL, PCRED, wintypes = self._load()
        count = wintypes.DWORD(0)
        arr = ctypes.POINTER(PCRED)()
        prefix = f"{SERVICE}/{scope}/"
        if not adv.CredEnumerateW(prefix + "*", 0, ctypes.byref(count), ctypes.byref(arr)):
            if ctypes.get_last_error() == self.ERROR_NOT_FOUND:
                return []
            raise AtlasError("keychain_error", f"Windows Credential Manager list failed (error {ctypes.get_last_error()}).")
        try:
            out = [arr[i].contents.TargetName[len(prefix):] for i in range(count.value)]
        finally:
            adv.CredFree(arr)
        return sorted(out)


class _IndexedBackend:
    """macOS and Linux: raw item operations plus a JSON names index kept in a second item."""

    def _raw_put(self, scope, name, value): raise NotImplementedError
    def _raw_get(self, scope, name): raise NotImplementedError
    def _raw_delete(self, scope, name): raise NotImplementedError

    def _index(self, scope):
        try:
            return list(json.loads(self._raw_get(scope, INDEX) or "[]"))
        except ValueError:
            return []

    def put(self, scope, name, value):
        self._raw_put(scope, name, value)
        idx = self._index(scope)
        if name not in idx:
            self._raw_put(scope, INDEX, json.dumps(sorted(idx + [name])))

    def get(self, scope, name):
        return self._raw_get(scope, name)

    def delete(self, scope, name):
        existed = self._raw_delete(scope, name)
        idx = self._index(scope)
        if name in idx:
            self._raw_put(scope, INDEX, json.dumps([n for n in idx if n != name]))
        return existed

    def names(self, scope):
        return sorted(self._index(scope))


class MacBackend(_IndexedBackend):
    def _run(self, *args, check=True):
        return subprocess.run(["security", *args], capture_output=True, text=True, encoding="utf-8")

    def _acct(self, scope, name):
        return f"{scope}:{name}"

    def _raw_put(self, scope, name, value):
        r = self._run("add-generic-password", "-U", "-s", SERVICE, "-a", self._acct(scope, name), "-w", value)
        if r.returncode:
            raise AtlasError("keychain_error", "macOS Keychain refused the write.")

    def _raw_get(self, scope, name):
        r = self._run("find-generic-password", "-s", SERVICE, "-a", self._acct(scope, name), "-w")
        return r.stdout[:-1] if r.returncode == 0 and r.stdout.endswith("\n") else (r.stdout if r.returncode == 0 else None)

    def _raw_delete(self, scope, name):
        return self._run("delete-generic-password", "-s", SERVICE, "-a", self._acct(scope, name)).returncode == 0


class LinuxBackend(_IndexedBackend):
    def _attrs(self, scope, name):
        return ["service", SERVICE, "scope", scope, "name", name]

    def _raw_put(self, scope, name, value):
        r = subprocess.run(["secret-tool", "store", "--label", f"atlas {scope}/{name}", *self._attrs(scope, name)],
                           input=value, capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            raise AtlasError("keychain_error", "The Secret Service refused the write.")

    def _raw_get(self, scope, name):
        r = subprocess.run(["secret-tool", "lookup", *self._attrs(scope, name)],
                           capture_output=True, text=True, encoding="utf-8")
        return r.stdout if r.returncode == 0 and r.stdout != "" else None

    def _raw_delete(self, scope, name):
        existed = self._raw_get(scope, name) is not None
        subprocess.run(["secret-tool", "clear", *self._attrs(scope, name)], capture_output=True)
        return existed


def _keychain_backend():
    if sys.platform == "win32":
        return WindowsBackend()
    if sys.platform == "darwin":
        if shutil.which("security"):
            return MacBackend()
        advice = "the macOS 'security' tool was not found"
    else:
        if shutil.which("secret-tool"):
            return LinuxBackend()
        advice = "install libsecret-tools (secret-tool) and a Secret Service such as gnome-keyring"
    raise AtlasError("no_keychain", f"No OS keychain is available: {advice}. Secrets cannot be stored until one is.")


def _personal_backend():
    choice = os.environ.get("ATLAS_SECRET_BACKEND") or "keychain"
    if choice == "memory":
        return MemoryBackend()
    if choice == "keychain":
        return _keychain_backend()
    raise AtlasError("bad_backend", f"Unknown ATLAS_SECRET_BACKEND '{choice}'. Use memory or keychain.")


class AgeBackend:
    """Team secrets: <team>/.atlas/secrets/<name>.age, encrypted to every member's age_key.

    The value goes to age on stdin, never as an argument. Decryption needs the caller's identity file
    (env ATLAS_AGE_IDENTITY, else age_identity in config.json).
    """

    def __init__(self, team_dir: Path):
        self.dir = Path(team_dir)
        self.store = self.dir / ".atlas" / "secrets"

    @staticmethod
    def _age() -> str:
        exe = shutil.which("age")
        if not exe:
            raise AtlasError("age_missing", "The 'age' tool is not installed. Team secrets need it: https://age-encryption.org")
        return exe

    def _recipients(self) -> list[str]:
        try:
            data = json.loads((self.dir / "workspace.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            data = {}
        keys = [m.get("age_key") for m in (data.get("members") or []) if isinstance(m, dict) and m.get("age_key")]
        if not keys:
            raise AtlasError("no_recipients", "No team member has an age_key in workspace.json. Add each member's age public key first.")
        return keys

    def _identity(self) -> str:
        ident = os.environ.get("ATLAS_AGE_IDENTITY") or config.read_config().get("age_identity")
        if not ident:
            raise AtlasError("no_identity", "No age identity file. Set age_identity in config.json (or env ATLAS_AGE_IDENTITY).")
        return str(ident)

    def _file(self, name: str) -> Path:
        return self.store / f"{name}.age"

    def _encrypt(self, name: str, value: str, recipients: list[str]) -> None:
        exe = self._age()
        self.store.mkdir(parents=True, exist_ok=True)
        out = self._file(name)
        tmp = out.with_name(out.name + ".tmp")
        args = [exe]
        for k in recipients:
            args += ["-r", k]
        r = subprocess.run(args + ["-o", str(tmp)], input=value.encode("utf-8"), capture_output=True)
        if r.returncode:
            tmp.unlink(missing_ok=True)
            raise AtlasError("age_error", "age could not encrypt the secret (check the age_key values in workspace.json).")
        os.replace(tmp, out)

    def put(self, scope, name, value):
        self._encrypt(name, value, self._recipients())

    def get(self, scope, name):
        f = self._file(name)
        if not f.exists():
            return None
        exe = self._age()
        r = subprocess.run([exe, "-d", "-i", self._identity(), str(f)], capture_output=True)
        if r.returncode:
            raise AtlasError("age_error", "age could not decrypt the secret. Is your identity one of the recipients?")
        return r.stdout.decode("utf-8")

    def delete(self, scope, name):
        f = self._file(name)
        if not f.exists():
            return False
        f.unlink()
        return True

    def names(self, scope):
        return sorted(f.name[:-4] for f in self.store.glob("*.age")) if self.store.exists() else []

    def rekey(self) -> int:
        recipients = self._recipients()
        values = {n: self.get("", n) for n in self.names("")}  # decrypt everything before changing anything
        for n, v in values.items():
            self._encrypt(n, v, recipients)
        return len(values)


def _scope_and_backend(ws: str | None):
    root = config.get_root()
    target = config.resolve_target(root, ws)
    if target.type == "team":
        return target.name, AgeBackend(target.dir)
    return target.name, _personal_backend()


def _check_name(name: str) -> None:
    if not NAME_RE.fullmatch(name or ""):
        raise AtlasError("bad_name", "Bad secret name. Use lowercase letters, digits, dot, underscore and hyphen, starting with a letter or digit.")


# ---------------------------------------------------------------- public API

def set_secret(name: str, value: str, *, ws: str | None = None) -> dict:
    _check_name(name)
    if not value:
        raise AtlasError("empty_secret", "The secret value is empty.")
    scope, be = _scope_and_backend(ws)
    be.put(scope, name, value)
    return {"ok": True, "name": name, "scope": scope,
            "message": f"Stored secret '{name}' in {scope}. Reference it as secret:{name}."}


def get_secret(name: str, *, ws: str | None = None) -> dict:
    _check_name(name)
    scope, be = _scope_and_backend(ws)
    value = be.get(scope, name)
    if value is None:
        raise AtlasError("secret_not_found", f"No secret named '{name}' in {scope}.")
    return {"ok": True, "name": name, "value": value, "message": value}


def list_secrets(*, ws: str | None = None) -> dict:
    scope, be = _scope_and_backend(ws)
    names = be.names(scope)
    return {"ok": True, "scope": scope, "names": names,
            "message": "\n".join(names) if names else f"No secrets in {scope}."}


def rm_secret(name: str, *, ws: str | None = None) -> dict:
    _check_name(name)
    scope, be = _scope_and_backend(ws)
    if not be.delete(scope, name):
        raise AtlasError("secret_not_found", f"No secret named '{name}' in {scope}.")
    return {"ok": True, "name": name, "message": f"Removed secret '{name}' from {scope}."}


_AUTO_RE = re.compile(r"^auto-(\d{4,})$")


def store_auto(value: str, *, ws: str | None = None) -> str:
    """Store under the next free auto-NNNN name and return the name."""
    if not value:
        raise AtlasError("empty_secret", "The secret value is empty.")
    scope, be = _scope_and_backend(ws)
    nums = [int(m.group(1)) for n in be.names(scope) if (m := _AUTO_RE.match(n))]
    n = max(nums, default=0) + 1
    while be.get(scope, f"auto-{n:04d}") is not None:  # never overwrite a secret a file may point at
        n += 1
    name = f"auto-{n:04d}"
    be.put(scope, name, value)
    return name


def rekey(*, ws: str | None = None) -> dict:
    root = config.get_root()
    target = config.resolve_target(root, ws)
    if target.type != "team":
        raise AtlasError("not_team", "rekey applies to team workspaces only. Use --ws <team>.")
    n = AgeBackend(target.dir).rekey()
    return {"ok": True, "count": n, "message": f"Re-encrypted {n} secret(s) for the current members of {target.name}."}


def find_auto(value: str, *, ws: str | None = None) -> str | None:
    """Name of an existing auto-NNNN secret in this scope that holds the same value, else None."""
    scope, be = _scope_and_backend(ws)
    for n in be.names(scope):
        if _AUTO_RE.match(n) and be.get(scope, n) == value:
            return n
    return None


def auto_values(*, ws: str | None = None) -> dict[str, str]:
    """value -> name for every auto-NNNN secret in this scope. One pass, so callers can look up many values."""
    scope, be = _scope_and_backend(ws)
    out: dict[str, str] = {}
    for n in be.names(scope):
        if _AUTO_RE.match(n):
            v = be.get(scope, n)
            if v is not None:
                out.setdefault(v, n)
    return out
