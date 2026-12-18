"""Logging setup: LOG_LEVEL filters records from every logger, Django's included."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BASE_DIR = Path(__file__).resolve().parent.parent

EMIT_RECORDS = """
import logging

import django

django.setup()
logging.getLogger('django.request').info('django-info')
logging.getLogger('django.request').warning('django-warning')
logging.getLogger('myapp').info('app-info')
logging.getLogger('myapp').warning('app-warning')
"""


@pytest.mark.parametrize('level', ['WARNING', 'warning'])
def test_log_level_applies_to_django_loggers(level):
    # LOGGING is applied once, when Django starts, so each level needs a fresh process.
    env = {**os.environ, 'LOG_LEVEL': level, 'DJANGO_SETTINGS_MODULE': 'config.settings_test'}
    result = subprocess.run(
        [sys.executable, '-c', EMIT_RECORDS],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert 'django-warning' in result.stderr
    assert 'app-warning' in result.stderr
    assert 'django-info' not in result.stderr
    assert 'app-info' not in result.stderr
