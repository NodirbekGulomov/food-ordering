"""Logging setup: LOG_LEVEL filters records from every logger, Django's included,
and the JSON format keeps its base fields."""

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest

from config.log_formatters import JsonFormatter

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


def make_record(level=logging.INFO, exc_info=None, sinfo=None, extra=None):
    logger = logging.getLogger('orders.services')
    return logger.makeRecord(
        logger.name, level, __file__, 1, 'Order created: id=%s', (15,), exc_info, extra=extra, sinfo=sinfo
    )


def format_json(record):
    return json.loads(JsonFormatter().format(record))


def test_json_extra_fields_become_top_level_keys():
    entry = format_json(make_record(extra={'order_id': 15}))

    assert entry['message'] == 'Order created: id=15'
    assert entry['order_id'] == 15


def test_json_extra_cannot_replace_base_fields():
    entry = format_json(make_record(extra={'time': 0.42, 'level': 'vip', 'logger': 'x', 'stack': 's'}))

    assert entry['time'].endswith('Z')
    assert entry['level'] == 'INFO'
    assert entry['logger'] == 'orders.services'
    assert 'stack' not in entry
    assert entry['extra_time'] == 0.42
    assert entry['extra_level'] == 'vip'
    assert entry['extra_logger'] == 'x'
    assert entry['extra_stack'] == 's'


def test_json_keeps_exception_and_stack():
    try:
        raise ValueError('boom')
    except ValueError:
        exc_info = sys.exc_info()
    sinfo = 'Stack (most recent call last):\n  File "views.py", line 1, in create'

    entry = format_json(
        make_record(level=logging.ERROR, exc_info=exc_info, sinfo=sinfo, extra={'exception': 'fake'})
    )

    assert 'ValueError: boom' in entry['exception']
    assert entry['stack'] == sinfo
    assert entry['extra_exception'] == 'fake'
