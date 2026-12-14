"""Tests read English UI text: pin the language (the app would otherwise follow the computer)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def pytest_configure(config):
    from synvox_invoice import i18n
    i18n.set_lang("en", persist=False)
