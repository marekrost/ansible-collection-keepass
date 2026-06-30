# -*- coding: utf-8 -*-
# SPDX-License-Identifier: MIT
"""Unit tests for the shared CLI runner.

The runner is the seam where Ansible meets the upstream CLI — everything
exit-code- and argv-related lives here, so this is where mocking lives too.
"""

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import subprocess
from types import SimpleNamespace

import pytest

from plugins.module_utils import keepass_cli as kc


def _completed(rc=0, stdout=b"", stderr=b""):
    return SimpleNamespace(returncode=rc, stdout=stdout, stderr=stderr)


# ---- argv construction ------------------------------------------------------

def test_build_get_args_path_only():
    assert kc.build_get_args("Root/Auto/x") == ["Root/Auto/x"]


def test_build_get_args_with_all_flags():
    assert kc.build_get_args(
        "Root/Auto/x", field="attr:token", association="ansible-devops",
        all_matches=True,
    ) == [
        "Root/Auto/x", "--field", "attr:token",
        "--id", "ansible-devops", "--all",
    ]


def test_uvx_argv_pins_version(monkeypatch):
    monkeypatch.delenv(kc.LOCAL_SOURCE_ENV, raising=False)
    argv = kc._uvx_argv("9.9.9", "get-by-path", ["Foo/bar"])
    assert argv[:5] == [
        "uvx", "--from", "keepassxc-proxy-client==9.9.9",
        "keepassxc_proxy_client", "get-by-path",
    ]
    assert argv[5:] == ["Foo/bar"]


def test_local_source_env_overrides_from_spec(monkeypatch):
    monkeypatch.setenv(kc.LOCAL_SOURCE_ENV, "/home/me/src/keepassxc-proxy-client")
    argv = kc._uvx_argv("9.9.9", "get-by-path", ["Foo/bar"])
    assert argv[2] == "/home/me/src/keepassxc-proxy-client"
    # pinned version is ignored when the override is set
    assert "9.9.9" not in " ".join(argv)


def test_local_source_env_accepts_arbitrary_uv_spec(monkeypatch):
    monkeypatch.setenv(kc.LOCAL_SOURCE_ENV, "git+https://github.com/u/r@branch")
    argv = kc._uvx_argv("9.9.9", "get-by-path", ["x"])
    assert argv[2] == "git+https://github.com/u/r@branch"


# ---- exit-code mapping ------------------------------------------------------

@pytest.mark.parametrize("code,fragment", [
    (10, "not reachable"),
    (11, "locked"),
    (12, "Association not set up"),
    (13, "No KeePass entry matches"),
    (14, "field is not present"),
    (20, "protocol error"),
    (99, "Unexpected"),
])
def test_translate_exit_code(code, fragment):
    msg = kc.translate_exit_code(code, "get-by-path", ["Root/Auto/x"])
    assert fragment.lower() in msg.lower()


def test_translate_includes_target_in_not_found():
    msg = kc.translate_exit_code(13, "get-by-path", ["Root/Auto/missing"])
    assert "Root/Auto/missing" in msg


# ---- run_cli end-to-end (subprocess mocked) ---------------------------------

def test_run_cli_success(monkeypatch):
    captured = {}

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        return _completed(rc=0, stdout=b"hunter2\n", stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    stdout, stderr = kc.run_cli("get-by-path", ["Root/Auto/x"])
    assert stdout == "hunter2\n"
    assert stderr == ""
    assert "keepassxc_proxy_client" in captured["argv"]
    assert "get-by-path" in captured["argv"]


def test_run_cli_raises_on_nonzero(monkeypatch):
    monkeypatch.setattr(
        subprocess, "run",
        lambda argv, **kw: _completed(rc=13, stderr=b"not found\n"),
    )
    with pytest.raises(kc.KeepassCliError) as ei:
        kc.run_cli("get-by-path", ["Root/Auto/missing"])
    assert ei.value.exit_code == 13
    assert "not found" in ei.value.stderr
    assert "No KeePass entry matches" in str(ei.value)


def test_run_cli_missing_uvx(monkeypatch):
    def boom(*a, **kw):
        raise FileNotFoundError("uvx")
    monkeypatch.setattr(subprocess, "run", boom)
    with pytest.raises(kc.KeepassCliError) as ei:
        kc.run_cli("get-by-path", ["x"])
    assert ei.value.exit_code == -1
    assert "uvx" in str(ei.value)


# ---- stdout parsing ---------------------------------------------------------

def test_parse_stdout_scalar_strips_trailing_newline():
    assert kc.parse_stdout("hunter2\n", all_matches=False) == "hunter2"


def test_parse_stdout_scalar_no_newline():
    assert kc.parse_stdout("hunter2", all_matches=False) == "hunter2"


def test_parse_stdout_all_returns_list():
    out = kc.parse_stdout("a\nb\nc\n", all_matches=True)
    assert out == ["a", "b", "c"]


def test_parse_stdout_all_drops_empty_lines():
    out = kc.parse_stdout("a\n\nb\n", all_matches=True)
    assert out == ["a", "b"]
