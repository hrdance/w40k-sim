"""Keep the unit database up to date.

refresh() downloads the export if it changed and rebuilds the database when
the downloaded data is newer than what the app is serving. refresh_loop()
runs it in the background of the API: once at startup, then periodically.

To refresh by hand (e.g. with the API stopped), from backend/:
    uv run python -m w40k.data.refresh [--force]
"""

import asyncio
import logging
from collections.abc import Callable
from pathlib import Path

from w40k.config import Settings
from w40k.data.fetch import STAMP_FILE, fetch_all
from w40k.data.load import build_database
from w40k.data.parse import read_stamp
from w40k.db.models import SCHEMA_VERSION
from w40k.db.session import Database

log = logging.getLogger(__name__)

RETRY_SECONDS = 300  # how soon to retry when there's no data at all

Fetcher = Callable[..., bool]


def refresh(settings: Settings, db: Database, *, force: bool = False,
            fetch: Fetcher = fetch_all) -> bool:
    """Bring the database up to date. Returns True if a new one was activated."""
    # A database built by older code is rebuilt even if the export hasn't
    # changed, since its tables may not match what this code reads.
    current_schema = db.schema_version() in (None, SCHEMA_VERSION)
    try:
        # Rebuilding needs the CSVs, which may not be on disk even when the
        # stamp is (the refresh job pulls only the database and its stamp).
        fetch(settings.csv_dir, force=force or not current_schema)
    except Exception:
        if db.ready:
            raise  # keep serving the current data; the loop logs and retries
        # No data at all: fall back to whatever CSVs we already have.
        log.exception("Download failed; trying previously downloaded files")

    if not (settings.csv_dir / STAMP_FILE).exists():
        raise RuntimeError(f"No downloaded data in {settings.csv_dir}")

    # Compare against the database's own stamp, not just the CSVs', so a
    # failed build is retried next time even though the download succeeded.
    csv_stamp = read_stamp(settings.csv_dir)
    info = db.info()
    if not force and info is not None and info.source_stamp == csv_stamp and current_schema:
        log.info("Unit data is up to date (%s)", csv_stamp)
        return False
    if info is not None and not current_schema:
        log.info("Rebuilding unit database for schema version %d", SCHEMA_VERSION)

    path: Path = db.new_db_path()
    summary = build_database(settings.csv_dir, path)
    log.info("Built unit database from export %s: %d units, %d weapon profiles, %d warnings",
             summary.source_stamp, summary.units, summary.weapons, len(summary.warnings))
    db.activate(path)
    return True


async def refresh_loop(settings: Settings, db: Database) -> None:
    """Refresh now, then every settings.refresh_hours. Runs until cancelled."""
    interval = settings.refresh_hours * 3600
    while True:
        try:
            # The import is blocking (network + SQLite), so run it in a thread
            # to keep the API responsive meanwhile.
            await asyncio.to_thread(refresh, settings, db)
            delay = interval
        except Exception:
            log.exception("Unit data refresh failed")
            delay = interval if db.ready else RETRY_SECONDS
        await asyncio.sleep(delay)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Download and rebuild the unit database")
    parser.add_argument("--force", action="store_true", help="rebuild even if unchanged")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    settings = Settings.from_env()
    db = Database(settings.db_dir)
    db.open_latest()
    refresh(settings, db, force=args.force)
    db.close()


if __name__ == "__main__":
    main()
