"""Smoke tests: settings load, the test database works and the API docs are served."""

import pytest
from django.db import connection
from django.urls import reverse


@pytest.mark.django_db
def test_database_is_reachable():
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
        assert cursor.fetchone() == (1,)


@pytest.mark.parametrize('url_name', ['schema', 'swagger-ui', 'redoc'])
def test_api_docs_are_public(client, url_name):
    response = client.get(reverse(url_name))

    assert response.status_code == 200
