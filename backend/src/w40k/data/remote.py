"""Share the built unit database through S3.

On AWS the API and the refresh job run as separate Lambda functions, each
with its own throwaway disk. The refresh job builds the database and push()es
it to S3. The API pull()s it at startup.

Two objects are kept under the W40K_DB_S3_URI prefix:

- w40k.db: the database itself
- Last_update.csv: the Wahapedia stamp it was built from. Pulling this into
  the CSV folder lets fetch_all() skip the download when the export hasn't
  changed, even though the other CSVs aren't on this disk.

The database is uploaded before the stamp, so a half-finished push never
claims data the database doesn't have.

boto3 is imported only when no client is passed in. It comes with the Lambda
Python runtime, so it isn't a dependency for local use.
"""

import logging
from collections.abc import Callable
from typing import Protocol

from w40k.config import Settings
from w40k.data.fetch import STAMP_FILE
from w40k.data.refresh import refresh
from w40k.db.session import Database

log = logging.getLogger(__name__)

DB_KEY = "w40k.db"


class S3Client(Protocol):
    def download_file(self, Bucket: str, Key: str, Filename: str) -> None: ...
    def upload_file(self, Filename: str, Bucket: str, Key: str) -> None: ...


def split_uri(uri: str) -> tuple[str, str]:
    """'s3://bucket/some/prefix' -> ('bucket', 'some/prefix/')."""
    if not uri.startswith("s3://"):
        raise ValueError(f"Expected an s3:// URI, got {uri!r}")
    bucket, _, prefix = uri[len("s3://"):].partition("/")
    if not bucket:
        raise ValueError(f"No bucket in {uri!r}")
    prefix = prefix.strip("/")
    return bucket, f"{prefix}/" if prefix else ""


def _client(client: S3Client | None) -> S3Client:
    if client is not None:
        return client
    import boto3

    return boto3.client("s3")


def _is_missing(error: Exception) -> bool:
    code = getattr(error, "response", {}).get("Error", {}).get("Code")
    return code in {"404", "NoSuchKey", "NotFound"}


def pull(settings: Settings, db: Database, client: S3Client | None = None) -> bool:
    """Download and activate the shared database. False if there isn't one yet."""
    bucket, prefix = split_uri(settings.db_s3_uri or "")
    s3 = _client(client)
    path = db.new_db_path()
    try:
        s3.download_file(Bucket=bucket, Key=prefix + DB_KEY, Filename=str(path))
    except Exception as e:
        path.unlink(missing_ok=True)
        if _is_missing(e):
            log.warning("No shared unit database at s3://%s/%s yet", bucket, prefix + DB_KEY)
            return False
        raise
    db.activate(path)

    settings.csv_dir.mkdir(parents=True, exist_ok=True)
    try:
        s3.download_file(Bucket=bucket, Key=prefix + STAMP_FILE,
                         Filename=str(settings.csv_dir / STAMP_FILE))
    except Exception as e:
        if not _is_missing(e):
            raise
        # Without the stamp the next refresh just downloads everything again.
    return True


def push(settings: Settings, db: Database, client: S3Client | None = None) -> None:
    """Upload the active database and the stamp it was built from."""
    if db.path is None:
        raise RuntimeError("No active database to upload")
    bucket, prefix = split_uri(settings.db_s3_uri or "")
    s3 = _client(client)
    s3.upload_file(Filename=str(db.path), Bucket=bucket, Key=prefix + DB_KEY)
    s3.upload_file(Filename=str(settings.csv_dir / STAMP_FILE), Bucket=bucket,
                   Key=prefix + STAMP_FILE)
    log.info("Uploaded unit database %s to s3://%s/%s", db.path.name, bucket, prefix + DB_KEY)


def sync(settings: Settings, db: Database, client: S3Client | None = None,
           run_refresh: Callable[[Settings, Database], bool] = refresh) -> bool:
    """One refresh run for a machine with an empty disk: pull, refresh, push.

    Returns True if a new database was built and uploaded.
    """
    s3 = _client(client)
    pull(settings, db, s3)
    if not run_refresh(settings, db):
        return False
    push(settings, db, s3)
    return True
