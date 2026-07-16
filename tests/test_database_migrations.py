from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path


def _run_alembic(tmp_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    database_path = tmp_path / "migration_test.db"
    env = {
        **os.environ,
        "APP_ENV": "test",
        "ALEMBIC_DATABASE_URL": f"sqlite:///{database_path}",
    }
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        text=True,
        capture_output=True,
        check=True,
    )


def test_alembic_upgrade_and_sqlite_schema(tmp_path: Path) -> None:
    _run_alembic(tmp_path, "upgrade", "head")

    database_path = tmp_path / "migration_test.db"
    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "select name from sqlite_master where type = 'table'"
            ).fetchall()
        }
        indexes = {
            row[0]
            for row in connection.execute(
                "select name from sqlite_master where type = 'index'"
            ).fetchall()
        }

    assert "experts" in tables
    assert "alembic_version" in tables
    assert "ix_experts_department" in indexes
    assert "ix_experts_city" in indexes
    assert "ix_experts_availability" in indexes


def test_alembic_current_history_and_downgrade(tmp_path: Path) -> None:
    _run_alembic(tmp_path, "upgrade", "head")
    current = _run_alembic(tmp_path, "current")
    history = _run_alembic(tmp_path, "history")
    _run_alembic(tmp_path, "downgrade", "-1")

    database_path = tmp_path / "migration_test.db"
    with sqlite3.connect(database_path) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "select name from sqlite_master where type = 'table'"
            ).fetchall()
        }

    assert "202607160001" in current.stdout
    assert "202607160001" in history.stdout
    assert "experts" not in tables
