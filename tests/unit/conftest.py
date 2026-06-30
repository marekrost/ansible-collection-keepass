# -*- coding: utf-8 -*-
"""Make `plugins.*` importable in unit tests without installing the
collection. ansible-test sets the package path itself; this conftest is for
running pytest directly from the repo root.
"""

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)
