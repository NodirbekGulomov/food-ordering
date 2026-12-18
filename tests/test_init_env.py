"""scripts/init_env.py: setup messages and .env handling.

Every test works in a temporary folder with a fake clipboard: the real .env and
the user's clipboard are never touched.
"""

import pytest

from scripts import init_env

EXAMPLE = 'SECRET_KEY=\nDEBUG=True\nDATABASE_URL=postgres://USER:PASSWORD@localhost:5432/food_ordering\n'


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


def test_password_rotation_shows_how_to_change_it(env_file, monkeypatch, capsys):
    run_script(monkeypatch)
    capsys.readouterr()

    run_script(monkeypatch, '--rotate', 'db-password')

    out = capsys.readouterr().out
    assert '\\password food_user' in out
    assert 'createuser' not in out
