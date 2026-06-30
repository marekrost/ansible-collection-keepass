# -*- coding: utf-8 -*-
# Copyright (c) 2026 Marek Rost
# SPDX-License-Identifier: MIT

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = """
name: url
author: Marek Rost (@marekrost)
version_added: "0.1.0"
short_description: Read a secret from KeePassXC by URL.
description:
  - Resolves a secret by shelling out to C(keepassxc_proxy_client get).
  - URL-based lookups do not require "Allow access to entries"; KeePassXC's
    own browser-integration matching applies.
  - Fields C(url) and C(notes) are not available via this lookup — KeePassXC's
    C(get-logins) action does not return them. Use M(marekrost.keepass.path)
    if you need those fields.
options:
  _terms:
    description: Fully-qualified URLs (with scheme).
    required: true
  field:
    description: Which field to read. Same accepted values as M(marekrost.keepass.path).
    type: str
    default: password
  association:
    description: Association id; passed as C(--id). Omit to auto-discover.
    type: str
  all:
    description: If C(true), return a list of values. Maps to C(--all).
    type: bool
    default: false
"""

EXAMPLES = """
- name: read github token
  ansible.builtin.set_fact:
    gh_token: "{{ lookup('marekrost.keepass.url', 'https://github.com', field='attr:token') }}"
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

_UNAVAILABLE_FIELDS = {"url", "notes"}


class LookupModule(LookupBase):

    def run(self, terms, variables=None, **kwargs):
        self.set_options(var_options=variables, direct=kwargs)
        field = self.get_option("field")
        association = self.get_option("association")
        all_matches = self.get_option("all")

        if field and field.lower() in _UNAVAILABLE_FIELDS:
            raise AnsibleError(
                "field `{0}` is not available via URL-based lookup; "
                "KeePassXC's get-logins action does not return it. Use "
                "marekrost.keepass.path instead.".format(field)
            )

        results = []
        for term in terms:
            args = build_get_args(
                term, field=field, association=association,
                all_matches=all_matches,
            )
            try:
                stdout, _stderr = run_cli("get", args)
            except KeepassCliError as exc:
                raise AnsibleError(
                    "{0}\nstderr: {1}".format(str(exc), exc.stderr.strip())
                )
            results.append(parse_stdout(stdout, all_matches))
        return results
