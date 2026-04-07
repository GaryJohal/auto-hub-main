import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2
import psycopg2.extras


def _dsn() -> dict:
    return dict(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "agent_rbac"),
        user=os.getenv("DB_USER", "admin"),
        password=os.getenv("DB_PASSWORD", "password"),
    )


@contextmanager
def get_db():
    """Yield a psycopg2 connection with RealDictCursor.
    Commits on success, rolls back on error, always closes."""
    conn = psycopg2.connect(**_dsn(), cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Run schema migrations on startup. Safe to call every time (idempotent).
    Uses advisory lock to prevent deadlocks when multiple workers start simultaneously.
    """
    migrations_dir = Path(__file__).parent.parent / "migrations"
    migration_files = sorted(migrations_dir.glob("*.sql"))
    
    with get_db() as conn:
        with conn.cursor() as cur:
            # Advisory lock prevents multiple workers from running migrations simultaneously
            # Lock ID 12345 is arbitrary but must be consistent across workers
            cur.execute("SELECT pg_advisory_lock(12345)")
            try:
                for sql_path in migration_files:
                    cur.execute(sql_path.read_text())
            finally:
                cur.execute("SELECT pg_advisory_unlock(12345)")
