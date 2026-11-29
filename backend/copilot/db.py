"""Database and file storage locations.

Everything personal lives under COPILOT_DATA_DIR (default ./data), which is
git-ignored. Set COPILOT_DATABASE_URL to use PostgreSQL instead of SQLite.
"""
import os
from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

DATA_DIR = Path(os.environ.get("COPILOT_DATA_DIR", "data")).resolve()
DATABASE_URL = os.environ.get("COPILOT_DATABASE_URL", f"sqlite:///{DATA_DIR / 'copilot.db'}")

_engine = None


def engine():
    global _engine
    if _engine is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
        _engine = create_engine(DATABASE_URL, connect_args=args)
        from . import models  # noqa: F401  (register tables)
        SQLModel.metadata.create_all(_engine)
        _migrate(_engine)
    return _engine


def _migrate(eng):
    """Add columns that newer versions introduced, so old databases keep working."""
    from sqlalchemy import inspect, text
    insp = inspect(eng)
    with eng.begin() as conn:
        for table in SQLModel.metadata.sorted_tables:
            if not insp.has_table(table.name):
                continue
            have = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name in have:
                    continue
                default = col.default.arg if col.default is not None and not callable(col.default.arg) else None
                ddl = col.type.compile(dialect=eng.dialect)
                lit = "" if default is None else (f" DEFAULT {int(default)}" if isinstance(default, bool)
                                                  else f" DEFAULT {default}" if isinstance(default, (int, float))
                                                  else " DEFAULT '" + str(default).replace("'", "''") + "'")
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl}{lit}'))


def get_session():
    with Session(engine()) as s:
        yield s


def files_dir(job_id: int) -> Path:
    d = DATA_DIR / "applications" / str(job_id)
    d.mkdir(parents=True, exist_ok=True)
    return d
