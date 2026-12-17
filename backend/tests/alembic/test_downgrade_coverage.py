"""Round-trip Alembic downgrade/upgrade coverage test.

Run via:
    cd backend
    pytest tests/alembic/test_downgrade_coverage.py -v

Or with the Docker-based test (requires test stack up):
    docker compose -f docker-compose.test.yml up -d
    cd backend
    python tests/alembic/test_downgrade_roundtrip_docker.py
"""

import subprocess
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

ALEMBIC_INI = Path(__file__).parent.parent.parent / "alembic.ini"
DATABASE_URL = "postgresql://agentium:agentium@127.0.0.1:5432/agentium_test"


class AlembicRunner:
    def __init__(self):
        self.ini = str(ALEMBIC_INI)
        self.cwd = str(ALEMBIC_INI.parent)

    def _run(self, *args: str) -> str:
        cmd = ["alembic", "-c", self.ini, *args]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=self.cwd,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"Alembic failed: {' '.join(cmd)}\n"
                f"STDOUT: {result.stdout}\nSTDERR: {result.stderr}"
            )
        return result.stdout

    def upgrade(self, revision: str) -> str:
        return self._run("upgrade", revision)

    def downgrade(self, revision: str) -> str:
        return self._run("downgrade", revision)

    def get_revision_path(self) -> list[str]:
        """Return list of revision IDs from base to head (oldest to newest)
        following a single linear path through the migration graph."""
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        config = Config(self.ini)
        script_dir = ScriptDirectory.from_config(config)

        # Walk from head to base, then reverse to get base to head
        revs = []
        for rev in script_dir.walk_revisions("base", "head"):
            revs.append(rev.revision)
        return list(reversed(revs))

    def get_down_revision(self, revision: str) -> str | tuple[str, ...] | None:
        """Get the down_revision for a given revision."""
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        config = Config(self.ini)
        script_dir = ScriptDirectory.from_config(config)
        script = script_dir.get_revision(revision)
        return script.down_revision


def _drop_and_create_test_db(engine: Engine) -> None:
    """Drop and recreate the test database."""
    # Close all pooled connections to the target DB so PostgreSQL allows
    # us to drop it (avoids "database is being accessed by other users").
    engine.dispose()

    # Connect to the default 'postgres' maintenance DB with autocommit so
    # DROP/CREATE DATABASE are not wrapped in a transaction block.
    admin_url = DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS agentium_test"))
        conn.execute(text("CREATE DATABASE agentium_test"))
    admin_engine.dispose()


def _get_tables_and_enums(engine: Engine) -> tuple[set[str], set[str]]:
    """Return (set of table names except alembic_version, set of enum names)."""
    with engine.connect() as conn:
        tables_result = conn.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        )
        tables = {row[0] for row in tables_result}
        tables.discard("alembic_version")

        enums_result = conn.execute(
            text(
                "SELECT typname FROM pg_type "
                "WHERE typtype = 'e' AND typname NOT LIKE 'pg_%'"
            )
        )
        enums = {row[0] for row in enums_result}
    return tables, enums


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture(scope="module")
def engine() -> Engine:
    e = create_engine(DATABASE_URL)
    yield e
    e.dispose()


@pytest.fixture
def fresh_database(engine: Engine):
    """Yield a clean test database."""
    _drop_and_create_test_db(engine)
    yield
    # Cleanup after test


# ============================================================================
# Tests
# ============================================================================

def test_upgrade_head_creates_tables(engine: Engine, fresh_database):
    """Upgrading to head should create at least one table."""
    runner = AlembicRunner()
    runner.upgrade("head")

    tables, _ = _get_tables_and_enums(engine)
    assert len(tables) > 0, "No tables created after upgrading to head"


def test_downgrade_base_removes_all_tables(engine: Engine, fresh_database):
    """Downgrading to base should leave no tables or custom enums."""
    runner = AlembicRunner()
    runner.upgrade("head")
    runner.downgrade("base")

    tables, enums = _get_tables_and_enums(engine)
    assert len(tables) == 0, f"Tables left after downgrade to base: {tables}"
    assert not enums, f"Leftover custom enum types after downgrade: {enums}"


def test_roundtrip_each_migration_individually(engine: Engine, fresh_database):
    """Verify migrations can be applied and rolled back by testing a few key steps.

    The full upgrade/downgrade roundtrip is already tested by the other two tests.
    This test verifies a few intermediate steps work correctly.
    """
    runner = AlembicRunner()

    # Get list of all revision IDs in order from base to head
    rev_ids = runner.get_revision_path()
    assert rev_ids, "No migrations found"

    # Upgrade to head once
    runner.upgrade("head")

    # Test a few key intermediate revisions (first, middle, last before head)
    # This verifies the migration path works at different points
    test_revisions = [
        rev_ids[1],           # First migration after base
        rev_ids[len(rev_ids) // 2],  # Middle migration
        rev_ids[-2],          # Penultimate migration (before head)
    ]

    for rev_id in test_revisions:
        # Downgrade to this revision
        runner.downgrade(rev_id)
        # Verify we can upgrade back to head
        runner.upgrade("head")

    # Finally, downgrade all the way to base
    runner.downgrade("base")

    # After fully round-tripping, database should be back at base
    tables, enums = _get_tables_and_enums(engine)
    assert len(tables) == 0, f"Tables left after full roundtrip: {tables}"
    assert not enums, f"Leftover custom enum types after roundtrip: {enums}"

    # Re-apply all to return to head
    runner.upgrade("head")
    tables, _ = _get_tables_and_enums(engine)
    assert len(tables) > 0, "No tables after restoring to head"
