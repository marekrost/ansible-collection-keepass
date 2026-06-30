# -*- coding: utf-8 -*-
# Copyright (c) 2026 Marek Rost
# SPDX-License-Identifier: MIT

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = """
name: path
author: Marek Rost (@marekrost)
version_added: "0.1.0"
short_description: Read a secret from KeePassXC by group/title path.
description:
  - Resolves a secret at playbook runtime by shelling out to
    C(keepassxc_proxy_client get-by-path) on the operator's workstation.
  - Requires KeePassXC running, unlocked, with Browser Integration enabled,
    and "Allow access to entries" granted to the active association.
options:
  _terms:
    description: Slash-separated C(group/.../title) paths. Leading slash optional.
    required: true
  field:
    description:
      - Which field to read. Passed through as C(--field).
      - Accepted values: C(password), C(login)/C(username), C(name)/C(title),
        C(uuid), C(attr:<KEY>).
    type: str
    default: password
  association:
    description:
      - Association id stored by C(create --save). Passed as C(--id).
      - Omit to let the CLI auto-discover among stored associations.
    type: str
  all:
    description:
      - If C(true), return a list of values; errors on multi-match are
        suppressed. Maps to C(--all).
      - With the default C(false), a multi-match is an error.
    type: bool
    default: false
"""

EXAMPLES = """
- name: read mariadb root password
  ansible.builtin.set_fact:
    mariadb_root: "{{ lookup('marekrost.keepass.path', 'Root/Auto/cz-cra-01/mariadb-root') }}"

- name: read a custom attribute
  ansible.builtin.set_fact:
    token: "{{ lookup('marekrost.keepass.path', 'Root/Auto/api', field='attr:token') }}"
"""

RETURN = """
_raw:
  description: The field value, or a list of values when C(all=true).
  type: list
  elements: str
"""

from ansible.errors import AnsibleError
from ansible.plugins.lookup import LookupBase

from ansible_collections.marekrost.keepass.plugins.module_utils.keepass_cli import (
    KeepassCliError,
    build_get_args,
    parse_stdout,
    run_cli,
)


class LookupModule(LookupBase):

    def run(self, terms, variables=None, **kwargs):
        self.set_options(var_options=variables, direct=kwargs)
        field = self.get_option("field")
        association = self.get_option("association")
        all_matches = self.get_option("all")

        results = []
        for term in terms:
            path = term.lstrip("/")
            args = build_get_args(
                path, field=field, association=association,
                all_matches=all_matches,
            )
            try:
                stdout, _stderr = run_cli("get-by-path", args)
            except KeepassCliError as exc:
                raise AnsibleError(
                    "{0}\nstderr: {1}".format(str(exc), exc.stderr.strip())
                )
            results.append(parse_stdout(stdout, all_matches))
        return results
