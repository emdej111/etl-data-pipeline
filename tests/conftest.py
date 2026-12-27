"""
Test safety: no test may reach the real database.

1. A non-local DATABASE_URL in the environment aborts the whole run.
2. DATABASE_URL is then replaced by a dead local address BEFORE config is
   imported. load_dotenv() never overrides existing variables, so the real
   address in .env is not used.
3. Database tests get their own temporary PostgreSQL server.
"""

import os
import socket
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from db_guard import is_local_url


def _refuse_unless_local(url: str) -> None:
    if not is_local_url(url):
        # Never print the address itself: it contains the password.
        pytest.exit("REFUSED: DATABASE_URL does not point to localhost.", returncode=3)


if os.environ.get("DATABASE_URL"):
    _refuse_unless_local(os.environ["DATABASE_URL"])
os.environ["DATABASE_URL"] = "postgresql://nobody@127.0.0.1:1/none"

from config import config  # noqa: E402  (must follow the lines above)

_refuse_unless_local(config.DATABASE_URL or "")


def _postgres_bin() -> Path:
    """Return the newest installed PostgreSQL bin directory (Debian/Ubuntu)."""
    found = sorted(
        Path("/usr/lib/postgresql").glob("*/bin/initdb"),
        key=lambda path: int(path.parts[-3]),
    )
    if not found:
        pytest.fail("PostgreSQL is not installed (sudo apt install postgresql)")
    return found[-1].parent


@pytest.fixture(scope="session")
def postgres_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    """Run a throwaway PostgreSQL server on a free localhost port."""
    bin_dir = _postgres_bin()
    root = tmp_path_factory.mktemp("pg")
    data = root / "data"
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    subprocess.run(
        [bin_dir / "initdb", "-D", data, "-U", "test", "-A", "trust", "-E", "UTF8", "--no-sync"],
        check=True, stdout=subprocess.DEVNULL,
    )
    options = f"-p {port} -c listen_addresses=127.0.0.1 -c unix_socket_directories='' -c fsync=off"
    subprocess.run(
        [bin_dir / "pg_ctl", "-D", data, "-l", root / "log", "-o", options, "-w", "start"],
        check=True, stdout=subprocess.DEVNULL,
    )
    try:
        yield f"postgresql://test@127.0.0.1:{port}/postgres"
    finally:
        subprocess.run(
            [bin_dir / "pg_ctl", "-D", data, "-m", "immediate", "-w", "stop"],
            check=True, stdout=subprocess.DEVNULL,
        )
