"""Log formatters used by the LOGGING setting."""

import json
import logging
from datetime import UTC, datetime

# Attributes every LogRecord has; anything else was passed via `extra=`.
_STANDARD_ATTRS = frozenset(vars(logging.LogRecord('', 0, '', 0, '', (), None))) | {
    'message',
    'asctime',
    'taskName',
}

# Keys the formatter writes itself; a field passed via `extra=` never replaces them.
_BASE_FIELDS = frozenset({'time', 'level', 'logger', 'message', 'exception', 'stack'})


class JsonFormatter(logging.Formatter):
    """Format each record as one JSON object per line, with the time in UTC.

    Fields passed with ``logger.info(..., extra={'order_id': 15})`` become
    top-level keys, so logs can be filtered by field (e.g. with jq). An extra
    field named like a base field gets an ``extra_`` prefix instead of
    replacing it: ``extra={'time': 0.42}`` is written as ``"extra_time": 0.42``.
    """

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            'time': datetime.fromtimestamp(record.created, UTC)
            .isoformat(timespec='milliseconds')
            .replace('+00:00', 'Z'),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }
        if record.exc_info:
            entry['exception'] = self.formatException(record.exc_info)
        if record.stack_info:
            entry['stack'] = self.formatStack(record.stack_info)
        for key, value in vars(record).items():
            if key in _STANDARD_ATTRS or key.startswith('_'):
                continue
            while key in _BASE_FIELDS or key in entry:
                key = f'extra_{key}'
            entry[key] = value
        return json.dumps(entry, ensure_ascii=False, default=str)
