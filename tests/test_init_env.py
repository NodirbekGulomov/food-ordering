"""scripts/init_env.py: setup messages and .env handling.

Every test works in a temporary folder with a fake clipboard: the real .env and
the user's clipboard are never touched.
"""

import stat
import sys
from pathlib import Path

import environ
import pytest

from scripts import init_env

BASE_DIR = Path(__file__).resolve().parent.parent

EXAMPLE ='SECRET_KEY=\nDEBUG=True\nDATABASE_URL=postgres://USER:PASSWORD@localhost:5432/food_ordering\n'


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    example = tmp_path / '.env.example'
    example.write_text(EXAMPLE, encoding='utf-8')
    monkeypatch.setattr(init_env, 'ENV_FILE', tmp_path / '.env')
    monkeypatch.setattr(init_env, 'EXAMPLE_FILE', example)
    monkeypatch.setattr(init_env, 'copy_to_clipboard', lambda text: True)
    return tmp_path / '.env'


def run_script(monkeypatch, *args):
    monkeypatch.setattr('sys.argv', ['init_env.py', *args])
    init_env.main()


def test_first_run_shows_how_to_create_role_and_database(env_file, monkeypatch, capsys):
    run_script(monkeypatch)

    out = capsys.readouterr().out
    assert env_file.exists()  # written to the temporary folder, not the project
    assert 'createuser -U postgres --createdb --pwprompt food_user' in out
    assert 'createdb -U postgres --owner food_user food_ordering' in out
    assert '\\password' not in out


def test_env_example_ships_no_secret_key():
    # Copied as-is, a placeholder key would work and is public in this repo.
    lines = (BASE_DIR / '.env.example').read_text(encoding='utf-8').splitlines()

    assert init_env.get_env_value(lines, 'SECRET_KEY') == ''


def test_first_run_fills_in_secret_key(env_file, monkeypatch):
    run_script(monkeypatch)

    lines = env_file.read_text(encoding='utf-8').splitlines()
    assert len(init_env.get_env_value(lines, 'SECRET_KEY')) >= 50


def test_password_rotation_shows_how_to_change_it(env_file, monkeypatch, capsys):
    run_script(monkeypatch)
    capsys.readouterr()

    run_script(monkeypatch, '--rotate', 'db-password')

    out = capsys.readouterr().out
    assert '\\password food_user' in out
    assert 'createuser' not in out


@pytest.mark.skipif(sys.platform == 'win32', reason='file modes are POSIX-only; Windows uses ACLs')
def test_env_file_is_readable_by_owner_only(env_file, monkeypatch):
    run_script(monkeypatch)

    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600


def test_env_file_stays_writable_for_rotation(env_file, monkeypatch):
    # A stricter mode such as 0o400 would make the file read-only, also on Windows.
    run_script(monkeypatch)

    run_script(monkeypatch, '--rotate', 'secret-key')

    assert env_file.exists()


@pytest.mark.parametrize(
    ('url', 'expected'),
    [
        ('postgres://USER:PASSWORD@localhost:5432/food_ordering', 'postgres://food_user:pw@localhost:5432/food_ordering'),
        ('postgres://USER:PASSWORD@[::1]:5432/food_ordering', 'postgres://food_user:pw@[::1]:5432/food_ordering'),
        ('postgres://USER:PASSWORD@localhost/food_ordering', 'postgres://food_user:pw@localhost/food_ordering'),
        ('postgres:///food_ordering', 'postgres://food_user:pw@localhost/food_ordering'),
    ],
)
def test_db_credentials_keep_host_and_port(url, expected):
    assert init_env.with_db_credentials(url, 'food_user', 'pw') == expected


def test_ipv6_database_url_stays_readable_by_settings():
    url = init_env.with_db_credentials('postgres://USER:PASSWORD@[::1]:5432/food_ordering', 'food_user', 'pw')

    config = environ.Env.db_url_config(url)

    assert (config['HOST'], config['PORT']) == ('::1', 5432)
