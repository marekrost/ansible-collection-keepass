#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright (c) 2026 Marek Rost
# SPDX-License-Identifier: MIT

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = """
module: check_keyring
short_description: Verify the right KeePassXC database is unlocked.
description:
  - Reads the sentinel entry from the unlocked database and compares the
    password against a committed constant. A successful match proves the
    operator has the right C(.kdbx) open, not just *some* database that
    happens to share the association id.
  - Intended to run once at the top of any playbook that reads secrets.
version_added: "0.1.0"
author: Marek Rost (@marekrost)
options:
  keyring_name:
    description:
      - Optional per-vault discriminator. When set, the sentinel path becomes
        C(Root/_ansible-sentinel-<keyring_name>) and C(expected_value) must
        be supplied (typically from a per-vault mapping in the playbook).
    type: str
  sentinel_path:
    description: Override the sentinel entry path entirely.
    type: str
  expected_value:
    description:
      - Expected sentinel password. Defaults to the committed constant
        C(devops-keyring-ok). Required when C(keyring_name) is set.
    type: str
  association:
    description: Association id; passed to the CLI as C(--id).
    type: str
"""

EXAMPLES = """
- name: preflight — devops keyring
  marekrost.keepass.check_keyring:

- name: preflight — client-specific vault
  marekrost.keepass.check_keyring:
    keyring_name: acme
    expected_value: "{{ keepass_sentinels['acme'] }}"
"""

RETURN = """
sentinel_path:
  description: The path that was checked.
  type: str
  returned: always
"""

from ansible.module_utils.basic import AnsibleModule

from ansible_collections.marekrost.keepass.plugins.module_utils.keepass_cli import (
    DEFAULT_SENTINEL_PATH,
    DEFAULT_SENTINEL_VALUE,
    EXIT_NOT_FOUND,
    KeepassCliError,
    build_get_args,
    parse_stdout,
    run_cli,
)


def main():
    module = AnsibleModule(
        argument_spec=dict(
            keyring_name=dict(type="str"),
            sentinel_path=dict(type="str"),
            expected_value=dict(type="str", no_log=True),
            association=dict(type="str"),
        ),
        supports_check_mode=True,
    )

    keyring_name = module.params["keyring_name"]
    sentinel_path = module.params["sentinel_path"]
    expected_value = module.params["expected_value"]
    association = module.params["association"]

    if sentinel_path is None:
        if keyring_name:
            sentinel_path = "Root/_ansible-sentinel-{0}".format(keyring_name)
        else:
            sentinel_path = DEFAULT_SENTINEL_PATH

    if expected_value is None:
        if keyring_name:
            module.fail_json(
                msg=(
                    "expected_value is required when keyring_name is set; "
                    "supply it from a per-vault mapping."
                ),
                sentinel_path=sentinel_path,
            )
        expected_value = DEFAULT_SENTINEL_VALUE

    args = build_get_args(sentinel_path, field="password", association=association)
    try:
        stdout, _stderr = run_cli("get-by-path", args)
    except KeepassCliError as exc:
        if exc.exit_code == EXIT_NOT_FOUND:
            module.fail_json(
                msg=(
                    "Sentinel entry missing in this keyring — wrong `.kdbx` "
                    "is unlocked (looked for `{0}`).".format(sentinel_path)
                ),
                sentinel_path=sentinel_path,
            )
        module.fail_json(
            msg="{0}\nstderr: {1}".format(str(exc), exc.stderr.strip()),
            sentinel_path=sentinel_path,
        )

    actual = parse_stdout(stdout, all_matches=False)
    if actual != expected_value:
        module.fail_json(
            msg=(
                "Wrong keyring unlocked: sentinel at `{0}` did not match the "
                "expected constant.".format(sentinel_path)
            ),
            sentinel_path=sentinel_path,
        )

    module.exit_json(changed=False, sentinel_path=sentinel_path)


if __name__ == "__main__":
    main()
