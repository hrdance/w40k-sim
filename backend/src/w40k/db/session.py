"""Tracks which SQLite file the app is reading, and swaps it on refresh.

Each import builds a new file named w40k-<timestamp>.db. Once it's built,
activate() points the app at it and tries to delete older files. On Windows
a file can't be deleted while a connection still has it open, so failures
are ignored and retried on the next cleanup.
"""

import logging
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

from w40k.db.models import ImportInfo

log = logging.getLogger(__name__)

DB_GLOB = "w40k-*.db"


class DataNotReady(Exception):
    pass


class Database:
    def __init__(self, db_dir: Path):
        self.db_dir = db_dir
        self._engine: Engine | None = None
        self._path: Path | None = None
        self._lock = threading.Lock()

    @property
    def ready(self) -> bool:
        return self._engine is not None

    @property
    def path(self) -> Path | None:
        return self._path

    def new_db_path(self) -> Path:
        self.db_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        return self.db_dir / f"w40k-{stamp}.db"

    def open_latest(self) -> bool:
        """Activate the newest existing database, e.g. after a restart."""
        candidates = sorted(self.db_dir.glob(DB_GLOB)) if self.db_dir.exists() else []
        if not candidates:
            return False
        self.activate(candidates[-1])  # timestamped names sort oldest -> newest
        return True

    def activate(self, path: Path) -> None:
        uri = f"{path.resolve().as_uri()}?mode=ro"  # the API only ever reads
        engine = create_engine(
            "sqlite://",
            creator=lambda: sqlite3.connect(uri, uri=True, check_same_thread=False),
        )
        with self._lock:
            old, self._engine, self._path = self._engine, engine, path
        if old is not None:
            old.dispose()
        log.info("Using unit database %s", path.name)
        self.cleanup()

    def cleanup(self) -> None:
        """Delete database files other than the active one, where possible."""
        for p in self.db_dir.glob(DB_GLOB):
            if p != self._path:
                try:
                    p.unlink()
                except PermissionError:
                    pass  # still open somewhere; try again next time

    def session(self) -> Session:
        engine = self._engine
        if engine is None:
            raise DataNotReady("Unit data has not been loaded yet")
        return Session(engine)

    def info(self) -> ImportInfo | None:
        if not self.ready:
            return None
        with self.session() as s:
            return s.scalars(select(ImportInfo)).first()

    def schema_version(self) -> int | None:
        """The SCHEMA_VERSION the active database was built with (0 if it
        predates versioning), or None if none is active."""
        if not self.ready:
            return None
        with self.session() as s:
            return s.connection().exec_driver_sql("PRAGMA user_version").scalar()

    def close(self) -> None:
        with self._lock:
            old, self._engine, self._path = self._engine, None, None
        if old is not None:
            old.dispose()
