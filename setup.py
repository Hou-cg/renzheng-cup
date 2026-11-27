"""Compatibility shim.

All project metadata lives in ``pyproject.toml``; this file exists only so that
pips older than 21.3 (which require a ``setup.py``) can still install the package
in editable mode:

    pip install -e . --no-deps

With a modern pip the shim is never read. Do not add metadata here.
"""

from setuptools import setup

setup()
