"""Secret store and commands. All values are obviously fake. Real-keychain tests need ATLAS_TEST_REAL_KEYCHAIN=1."""
import io
import json
import os
import sys

import pytest

from atlas_cli import cli, commands, secrets
from atlas_cli.errors import AtlasError

FAKE = "fake-" + "value-123"
UNI = "p\u00e4ss-\u4e2d\u6587-\U0001f600-" + "fake"
REAL_KC = os.environ.get("ATLAS_TEST_REAL_KEYCHAIN") == "1"


@pytest.fixture
def two(root, memory_secrets):
    commands.setup(root, ["alpha", "beta"])
    return root


def run(argv, capsys):
    code = cli.main(argv)
    out = capsys.readouterr()
    return code, out.out, out.err


def test_set_get_roundtrip_and_unicode(two):
    secrets.set_secret("k1", UNI)
    assert secrets.get_secret("k1")["value"] == UNI
    secrets.set_secret("k1", FAKE)  # overwrite
    r = secrets.get_secret("k1")
    assert r["value"] == FAKE and r["ok"] and r["name"] == "k1"


def test_get_missing_raises_secret_not_found(two):
    with pytest.raises(AtlasError) as e:
        secrets.get_secret("nope")
    assert e.value.code == "secret_not_found"


def test_list_returns_names_only(two):
    secrets.set_secret("b-key", FAKE)
    secrets.set_secret("a-key", FAKE)
    r = secrets.list_secrets()
    assert r["names"] == ["a-key", "b-key"]
    assert FAKE not in json.dumps(r) and FAKE not in r["message"]


def test_rm_then_get_missing(two):
    secrets.set_secret("k1", FAKE)
    assert secrets.rm_secret("k1")["ok"]
    with pytest.raises(AtlasError) as e:
        secrets.get_secret("k1")
    assert e.value.code == "secret_not_found"
    with pytest.raises(AtlasError) as e:
        secrets.rm_secret("k1")
    assert e.value.code == "secret_not_found"


def test_bad_name_and_empty_value(two):
    for bad in ("Bad", "-x", "a b", "", "a/b", "../x"):
        with pytest.raises(AtlasError) as e:
            secrets.set_secret(bad, FAKE)
        assert e.value.code == "bad_name"
    with pytest.raises(AtlasError) as e:
        secrets.set_secret("ok", "")
    assert e.value.code == "empty_secret"
    with pytest.raises(AtlasError) as e:
        secrets.get_secret("Bad")
    assert e.value.code == "bad_name"


def test_scopes_are_isolated(two):
    secrets.set_secret("same", "v-self")
    secrets.set_secret("same", "v-alpha", ws="alpha")
    secrets.set_secret("same", "v-beta", ws="beta")
    assert secrets.get_secret("same")["value"] == "v-self"
    assert secrets.get_secret("same", ws="alpha")["value"] == "v-alpha"
    assert secrets.get_secret("same", ws="beta")["value"] == "v-beta"
    assert secrets.list_secrets(ws="alpha")["names"] == ["same"]
    secrets.rm_secret("same", ws="alpha")
    assert secrets.get_secret("same", ws="beta")["value"] == "v-beta"


def test_set_from_stdin_strips_one_newline(two, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("line-fake\n\n"))
    code, out, err = run(["secret", "set", "fromin"], capsys)
    assert code == 0
    assert secrets.get_secret("fromin")["value"] == "line-fake\n"


def test_set_with_value_flag_and_text_get(two, capsys):
    assert run(["secret", "set", "k2", "--value", FAKE], capsys)[0] == 0
    code, out, _ = run(["secret", "get", "k2"], capsys)
    assert code == 0 and out == FAKE + "\n"


def test_set_json_output_has_no_value(two, capsys):
    code, out, _ = run(["secret", "set", "k3", "--value", FAKE, "--json"], capsys)
    assert code == 0 and FAKE not in out and json.loads(out)["ok"]
    for argv in (["secret", "list", "--json"], ["secret", "rm", "k3", "--json"]):
        code, out, _ = run(argv, capsys)
        assert code == 0 and FAKE not in out


def test_cli_get_missing_is_clean_error(two, capsys):
    code, out, err = run(["secret", "get", "nope", "--json"], capsys)
    assert code == 1 and json.loads(out)["error"] == "secret_not_found"


def test_store_auto_numbers_from_max_plus_one(two):
    assert secrets.store_auto("v1") == "auto-0001"
    assert secrets.store_auto("v2") == "auto-0002"
    secrets.rm_secret("auto-0001")
    assert secrets.store_auto("v3") == "auto-0003"
    secrets.set_secret("auto-0009", "v9")
    assert secrets.store_auto("v4") == "auto-0010"
    assert secrets.store_auto("w1", ws="alpha") == "auto-0001"


def test_value_never_written_under_root(two):
    secrets.set_secret("k4", FAKE)
    secrets.set_secret("k5", UNI, ws="alpha")
    for dirpath, _d, fns in os.walk(two):
        for fn in fns:
            data = (os.path.join(dirpath, fn))
            blob = open(data, "rb").read()
            assert FAKE.encode() not in blob and UNI.encode("utf-8") not in blob, fn


def test_no_backend_error_message(two, monkeypatch):
    monkeypatch.setenv("ATLAS_SECRET_BACKEND", "keychain")
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(secrets.shutil, "which", lambda _n: None)
    with pytest.raises(AtlasError) as e:
        secrets.set_secret("k6", FAKE)
    assert e.value.code == "no_keychain"
    assert "secret-tool" in e.value.message and FAKE not in e.value.message


# ---------------------------------------------------------------- real Windows keychain (opt in)

winkc = pytest.mark.skipif(not (sys.platform == "win32" and REAL_KC),
                           reason="needs Windows and ATLAS_TEST_REAL_KEYCHAIN=1")


@winkc
def test_windows_keychain_roundtrip_long_and_unicode_value(two, monkeypatch):
    monkeypatch.setenv("ATLAS_SECRET_BACKEND", "keychain")
    name = "atlas-test-" + os.urandom(4).hex()
    long_unicode = ("\u00fc\u4e2d" * 300) + "-fake"  # over 512 bytes
    try:
        secrets.set_secret(name, long_unicode, ws="alpha")
        assert secrets.get_secret(name, ws="alpha")["value"] == long_unicode
        assert name in secrets.list_secrets(ws="alpha")["names"]
    finally:
        try:
            secrets.rm_secret(name, ws="alpha")
        except AtlasError:
            pass
    with pytest.raises(AtlasError):
        secrets.get_secret(name, ws="alpha")


@winkc
def test_windows_keychain_rejects_over_2560_bytes(two, monkeypatch):
    monkeypatch.setenv("ATLAS_SECRET_BACKEND", "keychain")
    with pytest.raises(AtlasError) as e:
        secrets.set_secret("atlas-test-big", "x" * 1281, ws="alpha")  # 2562 bytes in UTF-16
    assert e.value.code == "secret_too_large"


def test_windows_size_limit_checked_before_any_api_call(two, monkeypatch):
    """Runs everywhere: the size rule is enforced by the backend wrapper, not only by Windows."""
    be = secrets.WindowsBackend()
    with pytest.raises(AtlasError) as e:
        be.put("self", "big", "x" * 1281)
    assert e.value.code == "secret_too_large"
