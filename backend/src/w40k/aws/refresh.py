"""AWS Lambda entry point for the scheduled refresh: w40k.aws.refresh.handler

Downloads the Wahapedia export if it changed, rebuilds the database and
uploads it to W40K_DB_S3_URI for the API to pick up. Invoke it with
{"force": true} to rebuild even if the export hasn't changed.
"""

import logging
from functools import partial

from w40k.config import Settings
from w40k.data import remote
from w40k.data.refresh import refresh
from w40k.db.session import Database

logging.getLogger().setLevel(logging.INFO)


def handler(event: dict | None, context: object = None) -> dict:
    settings = Settings.from_env()
    if not settings.db_s3_uri:
        raise RuntimeError("W40K_DB_S3_URI must be set for the refresh job")
    force = bool((event or {}).get("force"))
    db = Database(settings.db_dir)
    try:
        updated = remote.sync(settings, db, run_refresh=partial(refresh, force=force))
        info = db.info()
        return {
            "updated": updated,
            "source_stamp": info.source_stamp if info else None,
            "unit_count": info.unit_count if info else None,
        }
    finally:
        db.close()
