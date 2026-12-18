"""Settings for the test suite (used by pytest via pyproject.toml).

Only overrides that make tests safe and fast belong here; application
behaviour (permissions, pagination, CORS, ...) must stay as in settings.py.
"""

from copy import deepcopy

from .settings import *  # noqa: F403
from .settings import LOGGING as _BASE_LOGGING

# Tests create many users; the default hasher is deliberately slow.
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

# Keep test runs out of logs/app.log. Records still reach the root logger,
# so pytest's caplog fixture can assert on them.
LOGGING = deepcopy(_BASE_LOGGING)
LOGGING['handlers'].pop('file')
LOGGING['root']['handlers'] = ['console']
