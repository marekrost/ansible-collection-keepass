# -*- coding: utf-8 -*-
# Copyright (c) 2026 Marek Rost
# SPDX-License-Identifier: MIT
"""Shared subprocess wrapper around `uvx keepassxc-proxy-client`.

All Ansible-facing entry points (lookup plugins, action plugins) funnel through
``run_cli`` so exit-code translation and argv construction stay in one place.
"""

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import os
import subprocess

# Pinned upstream CLI version. Bumping is a one-line change per the spec.
KEEPASSXC_PROXY_CLIENT_VERSION = "0.4.0"

# Sentinel password committed in the collection. Rotation is a coordinated
# vault-edit + commit (see README).
DEFAULT_SENTINEL_VALUE = "devops-keyring-ok"
DEFAULT_SENTINEL_PATH = "Root/_ansible-sentinel"

EXIT_OK = 0
EXIT_SOCKET = 10
EXIT_LOCKED = 11
EXIT_ASSOCIATION = 12
EXIT_NOT_FOUND = 13
EXIT_FIELD_MISSING = 14
EXIT_PROTOCOL = 20


class KeepassCliError(Exception):
    """Raised when the CLI exits non-zero. Carries exit code + stderr."""

    def __init__(self, message, exit_code, stderr=""):
        super(KeepassCliError, self).__init__(message)
        self.exit_code = exit_code
        self.stderr = stderr


# Local-development override. When set, the value is passed to `uvx --from`
# verbatim instead of the pinned PyPI spec — typically a path to a checkout
# of the upstream client repo, e.g. /home/me/src/keepassxc-proxy-client. Also
# accepted: any `uv`-recognised source spec (git+https://..., file://..., or a
# version pin like `keepassxc-proxy-client==0.5.0a1`).
LOCAL_SOURCE_ENV = "KEEPASSXC_PROXY_CLIENT_LOCAL_PATH"


def _from_spec(version):
    """Return the value for `uvx --from`. Honours LOCAL_SOURCE_ENV."""
    override = os.environ.get(LOCAL_SOURCE_ENV)
    if override:
        return override
    return "keepassxc-proxy-client=={0}".format(version)


def _uvx_argv(version, subcommand, extra_args, uvx_binary="uvx"):
    return [
        uvx_binary,
        "--from",
        _from_spec(version),
        "keepassxc_proxy_client",
        subcommand,
    ] + list(extra_args)


def run_cli(subcommand, args, version=KEEPASSXC_PROXY_CLIENT_VERSION,
            uvx_binary=None, env=None):
    """Invoke the pinned CLI. Returns (stdout, stderr) on success.

    On non-zero exit, raises KeepassCliError. The caller is responsible for
    translating the exit code into a user-facing message — only the caller
    knows whether the operation was path-based, URL-based, or a sentinel check.
    """
    argv = _uvx_argv(version, subcommand, args, uvx_binary=uvx_binary or "uvx")

    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)

    try:
        completed = subprocess.run(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=proc_env,
            check=False,
        )
    except FileNotFoundError as exc:
        raise KeepassCliError(
            "`uvx` not found on PATH. Install uv (https://docs.astral.sh/uv/) "
            "on the Ansible controller. Original error: {0}".format(exc),
            exit_code=-1,
        )

    stdout = completed.stdout.decode("utf-8", errors="replace")
    stderr = completed.stderr.decode("utf-8", errors="replace")

    if completed.returncode != 0:
        raise KeepassCliError(
            translate_exit_code(completed.returncode, subcommand, args),
            exit_code=completed.returncode,
            stderr=stderr,
        )

    return stdout, stderr


def translate_exit_code(code, subcommand, args):
    """Map a CLI exit code to an operator-facing message.

    Per the spec's "Exit code mapping" table.
    """
    target = _describe_target(subcommand, args)
    table = {
        EXIT_SOCKET: (
            "KeePassXC is not reachable on this workstation; is it running "
            "with Browser Integration on?"
        ),
        EXIT_LOCKED: (
            "The devops keyring is locked; unlock it in KeePassXC and retry."
        ),
        EXIT_ASSOCIATION: (
            "Association not set up — run "
            "`uvx keepassxc-proxy-client create --save` once against the "
            "devops `.kdbx`."
        ),
        EXIT_NOT_FOUND: "No KeePass entry matches `{0}`.".format(target),
        EXIT_FIELD_MISSING: (
            "Entry matched but the requested field is not present "
            "(target: `{0}`).".format(target)
        ),
        EXIT_PROTOCOL: (
            "KeePassXC protocol error. Re-run with -vvv for a traceback."
        ),
    }
    if code in table:
        return table[code]
    return "Unexpected keepassxc-proxy-client exit code {0}.".format(code)


def _describe_target(subcommand, args):
    """Find the URL or path positional in argv for use in error messages."""
    for token in args:
        if not token.startswith("-"):
            return token
    return subcommand


def build_get_args(target, field=None, association=None, all_matches=False):
    """argv tail for `get` / `get-by-path`."""
    out = [target]
    if field:
        out += ["--field", field]
    if association:
        out += ["--id", association]
    if all_matches:
        out.append("--all")
    return out


def parse_stdout(stdout, all_matches):
    """Strip trailing newline from scalar; split into list for --all.

    With ``all_matches=False`` returns a single string. With ``all_matches=True``
    returns a list of strings — empty lines dropped.
    """
    if all_matches:
        return [line for line in stdout.split("\n") if line != ""] \
            if stdout.endswith("\n") else stdout.split("\n")
    if stdout.endswith("\n"):
        return stdout[:-1]
    return stdout
