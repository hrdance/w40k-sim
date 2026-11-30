import dataclasses
import shutil
from pathlib import Path

import pytest

from tests.conftest import no_fetch
from w40k.data import remote
from w40k.data.fetch import STAMP_FILE
from w40k.data.refresh import refresh
from w40k.db.session import Database


class MissingKey(Exception):
    response = {"Error": {"Code": "404"}}


class FakeS3:
    """Keeps objects as files in a folder, keyed by 'bucket/key'."""

    def __init__(self, root: Path):
        self.root = root
        self.uploads: list[str] = []

    def upload_file(self, Filename, Bucket, Key):
        dest = self.root / Bucket / Key
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Filename, dest)
        self.uploads.append(Key)

    def download_file(self, Bucket, Key, Filename):
        src = self.root / Bucket / Key
        if not src.exists():
            raise MissingKey(Key)
        shutil.copyfile(src, Filename)


def refresh_with_fixtures(settings, db):
    return refresh(settings, db, fetch=no_fetch)


@pytest.fixture
def s3(tmp_path):
    return FakeS3(tmp_path / "s3")


@pytest.fixture
def aws_settings(settings):
    return dataclasses.replace(settings, db_s3_uri="s3://bucket/unit-db")


def fresh_machine(settings, tmp_path, name):
    """Settings for a second machine with an empty disk, sharing the bucket."""
    return dataclasses.replace(settings, data_dir=tmp_path / name)


@pytest.mark.parametrize("uri, expected", [
    ("s3://bucket/unit-db", ("bucket", "unit-db/")),
    ("s3://bucket/a/b/", ("bucket", "a/b/")),
    ("s3://bucket", ("bucket", "")),
])
def test_split_uri(uri, expected):
    assert remote.split_uri(uri) == expected


@pytest.mark.parametrize("uri", ["bucket/key", "s3://", ""])
def test_split_uri_rejects_bad_uris(uri):
    with pytest.raises(ValueError):
        remote.split_uri(uri)


def test_pull_with_nothing_uploaded_yet(aws_settings, s3):
    db = Database(aws_settings.db_dir)
    assert remote.pull(aws_settings, db, s3) is False
    assert not db.ready
    assert list(aws_settings.db_dir.glob("*")) == []  # no half-downloaded file left


def test_sync_builds_and_uploads_then_api_pulls_it(aws_settings, s3, tmp_path):
    db = Database(aws_settings.db_dir)
    assert remote.sync(aws_settings, db, s3, run_refresh=refresh_with_fixtures) is True
    assert s3.uploads == ["unit-db/w40k.db", f"unit-db/{STAMP_FILE}"]  # database first
    db.close()

    api = fresh_machine(aws_settings, tmp_path, "api")
    api_db = Database(api.db_dir)
    assert remote.pull(api, api_db, s3) is True
    assert api_db.info().unit_count == 2
    assert (api.csv_dir / STAMP_FILE).exists()
    api_db.close()


def test_sync_skips_upload_when_export_unchanged(aws_settings, s3, tmp_path):
    db = Database(aws_settings.db_dir)
    remote.sync(aws_settings, db, s3, run_refresh=refresh_with_fixtures)
    db.close()

    # The next run starts on an empty disk. It pulls the database and stamp,
    # the (fake) download finds nothing new, so nothing is rebuilt or uploaded.
    second = fresh_machine(aws_settings, tmp_path, "second")
    shutil.copytree(aws_settings.csv_dir, second.csv_dir)  # stands in for the export
    s3.uploads.clear()
    db2 = Database(second.db_dir)
    assert remote.sync(second, db2, s3, run_refresh=refresh_with_fixtures) is False
    assert s3.uploads == []
    db2.close()


def test_pull_reraises_other_errors(aws_settings):
    class Broken:
        def download_file(self, **kwargs):
            raise PermissionError("access denied")

    db = Database(aws_settings.db_dir)
    with pytest.raises(PermissionError):
        remote.pull(aws_settings, db, Broken())
    assert list(aws_settings.db_dir.glob("*")) == []
