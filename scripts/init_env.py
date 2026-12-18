"""Create or update the local .env file with freshly generated secrets.

Usage:
    python scripts/init_env.py                          # first run: create .env from .env.example
    python scripts/init_env.py --rotate secret-key      # replace SECRET_KEY
    python scripts/init_env.py --rotate db-password     # replace the food_user password in DATABASE_URL

Secrets are written straight to .env and are never printed. A new database
password is copied to the clipboard (Windows), to be pasted when PostgreSQL asks
for it: `createuser --pwprompt` on the first run, `\\password food_user` in psql
after a rotation. The script prints the exact commands.

On Linux and macOS .env is made readable by its owner only (mode 600). Windows
ignores file modes: .env gets the folder's permissions, and on a drive such as
D:\\ every local user can read it. Keep the project under your user profile, or
restrict .env with icacls.
"""

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
EXAMPLE_FILE = BASE_DIR / ".env.example"
DB_USER = "food_user"


def get_env_value(lines: list[str], key: str) -> str | None:
    """Return the value of KEY from .env lines, or None if it is missing."""
    prefix = f"{key}="
    for line in lines:
        if line.startswith(prefix):
            return line[len(prefix):]
    return None


def set_env_value(lines: list[str], key: str, value: str) -> list[str]:
    """Return a new list of .env lines in which KEY=... holds the given value.

    The first KEY= line is replaced; if the key is missing, it is appended.
    Other lines (comments, blank lines, order) are kept as they are.
    """
    prefix = f"{key}="
    result = list(lines)
    for i, line in enumerate(result):
        if line.startswith(prefix):
            result[i] = prefix + value
            return result
    result.append(prefix + value)
    return result


def with_db_credentials(url: str, user: str, password: str) -> str:
    """Put user and password into a database URL, keeping scheme, host, port and name.

    The host part is kept as written, so IPv6 brackets ([::1]) and the port survive.
    """
    parts = urlsplit(url)
    host = parts.netloc.rpartition("@")[2] or "localhost"
    return urlunsplit(parts._replace(netloc=f"{user}:{password}@{host}"))


def copy_to_clipboard(text: str) -> bool:
    """Copy text to the Windows clipboard; return False on other systems or on error."""
    if sys.platform != "win32":
        return False
    try:
        subprocess.run("clip", input=text.encode("utf-16-le"), check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    return True


def rotate_secret_key(lines: list[str]) -> list[str]:
    return set_env_value(lines, "SECRET_KEY", secrets.token_urlsafe(50))


def rotate_db_password(lines: list[str]) -> list[str]:
    url = get_env_value(lines, "DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is missing in .env")
    password = secrets.token_urlsafe(32)
    lines = set_env_value(lines, "DATABASE_URL", with_db_credentials(url, DB_USER, password))
    if copy_to_clipboard(password):
        print("New database password copied to the clipboard.")
    else:
        print("Copy the new database password from DATABASE_URL in .env.")
    return lines


def db_setup_steps(lines: list[str], first_run: bool) -> str:
    """Return the PostgreSQL commands that put the new password into effect."""
    if not first_run:
        return f"Set it in PostgreSQL: psql -U postgres, then \\password {DB_USER} and paste it."
    db_name = urlsplit(get_env_value(lines, "DATABASE_URL") or "").path.lstrip("/")
    return (
        "Create the database role and the database (paste the password when asked):\n"
        f"    createuser -U postgres --createdb --pwprompt {DB_USER}\n"
        f"    createdb -U postgres --owner {DB_USER} {db_name}"
    )


ROTATORS = {
    "secret-key": rotate_secret_key,
    "db-password": rotate_db_password,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or update .env with new secrets.")
    parser.add_argument(
        "--rotate",
        nargs="+",
        choices=ROTATORS,
        metavar="NAME",
        help="secrets to replace in an existing .env: secret-key, db-password",
    )
    args = parser.parse_args()

    if args.rotate:
        if not ENV_FILE.exists():
            sys.exit(".env not found: run the script without --rotate first")
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
        names = list(dict.fromkeys(args.rotate))
    else:
        if ENV_FILE.exists():
            sys.exit(".env already exists: use --rotate to replace secrets")
        lines = EXAMPLE_FILE.read_text(encoding="utf-8").splitlines()
        names = list(ROTATORS)

    for name in names:
        lines = ROTATORS[name](lines)

    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # Owner-only on Linux/macOS. On Windows only the read-only flag can change,
    # and 0o600 keeps the file writable.
    os.chmod(ENV_FILE, 0o600)
    print("Updated in .env:", ", ".join(names))
    if "db-password" in names:
        print(db_setup_steps(lines, first_run=not args.rotate))


if __name__ == "__main__":
    main()
