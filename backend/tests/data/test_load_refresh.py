import sqlite3

import pytest
from sqlalchemy import select

from tests.conftest import no_fetch
from w40k.data.load import build_database
from w40k.data.refresh import refresh
from w40k.db.models import SCHEMA_VERSION, ImportInfo, Unit, Weapon
from w40k.db.session import Database


def test_build_database(settings, tmp_path):
    path = tmp_path / "out.db"
    summary = build_database(settings.csv_dir, path)

    assert (summary.units, summary.weapons) == (3, 7)
    assert path.exists()
    assert not path.with_name("out.db.building").exists()

    db = Database(tmp_path)
    db.activate(path)
    with db.session() as s:
        squad = s.scalars(select(Unit).where(Unit.name == "Line Squad")).one()
        assert squad.faction.name == "Test Force"
        assert [m.name for m in squad.models] == ["Squad Leader", "Trooper"]
        assert [(w.name, w.profile) for w in squad.weapons][:2] == [
            ("Pulse Rifle", "Focused"), ("Pulse Rifle", "Saturation")]
        blade = s.scalars(select(Weapon).where(Weapon.name == "Power Blade - Edge")).one()
        assert [k.name for k in blade.keywords] == ["anti", "lethal hits"]
        assert squad.loadout.startswith("The Squad Leader is equipped with:")
        assert [(d.model_line, d.group_line, d.raw_name) for d in squad.default_wargear][:2] == [
            (1, 3, "flame pistol"), (1, 4, "Power Blade - Edge")]
        assert s.scalars(select(ImportInfo)).one().source_stamp == "2026-11-23 01:43:36"
        assert [(a.name, a.model) for a in squad.abilities] == [
            ("Deep Strike", None), ("Stealth", "Squad Leader")]
        assert not squad.has_ability("stealth")  # only the leader has it
    assert db.schema_version() == SCHEMA_VERSION
    db.close()


def test_refresh_rebuilds_database_from_older_code(settings):
    db = Database(settings.db_dir)
    refresh(settings, db, fetch=no_fetch)
    first = db.path
    # Pretend the database was built before the current schema.
    with sqlite3.connect(first) as conn:
        conn.execute("PRAGMA user_version = 0")
    db.activate(first)

    assert refresh(settings, db, fetch=no_fetch) is True
    assert db.path != first
    assert db.schema_version() == SCHEMA_VERSION
    db.close()


def test_schema_rebuild_forces_download(settings):
    # The refresh job starts with only the database and its stamp, so an
    # unchanged export must still be downloaded before rebuilding.
    db = Database(settings.db_dir)
    refresh(settings, db, fetch=no_fetch)
    with sqlite3.connect(db.path) as conn:
        conn.execute("PRAGMA user_version = 0")
    db.activate(db.path)

    calls = []

    def recording_fetch(out_dir, *, force=False, **kwargs):
        calls.append(force)
        return False

    refresh(settings, db, fetch=recording_fetch)
    assert calls == [True]
    assert refresh(settings, db, fetch=recording_fetch) is False
    assert calls == [True, False]  # current schema: no forced download
    db.close()


def test_failed_build_leaves_nothing(settings, tmp_path):
    (settings.csv_dir / "Datasheets.csv").write_text("id|name|faction_id|\n")
    with pytest.raises(Exception):
        build_database(settings.csv_dir, tmp_path / "out.db")
    assert list(tmp_path.glob("out.db*")) == []


def test_refresh_builds_then_skips_when_unchanged(settings):
    db = Database(settings.db_dir)
    assert refresh(settings, db, fetch=no_fetch) is True
    assert db.ready
    first = db.path

    assert refresh(settings, db, fetch=no_fetch) is False
    assert db.path == first
    db.close()


def test_refresh_rebuilds_when_stamp_changes(settings):
    db = Database(settings.db_dir)
    refresh(settings, db, fetch=no_fetch)
    first = db.path

    (settings.csv_dir / "Last_update.csv").write_text("last_update|\n2026-12-01 00:00:00|\n")
    assert refresh(settings, db, fetch=no_fetch) is True
    assert db.path != first
    assert db.info().source_stamp == "2026-12-01 00:00:00"
    # The old file is cleaned up (or left for later if Windows still has it open).
    assert db.path.exists()
    db.close()


def test_failed_fetch_with_no_data_uses_local_files(settings):
    def broken_fetch(out_dir, **kwargs):
        raise OSError("network down")

    db = Database(settings.db_dir)
    assert refresh(settings, db, fetch=broken_fetch) is True
    db.close()


def test_failed_fetch_keeps_serving_existing_data(settings):
    db = Database(settings.db_dir)
    refresh(settings, db, fetch=no_fetch)
    before = db.path

    def broken_fetch(out_dir, **kwargs):
        raise OSError("network down")

    with pytest.raises(OSError):
        refresh(settings, db, fetch=broken_fetch)
    assert db.ready and db.path == before
    db.close()


def test_open_latest_picks_newest(settings):
    db = Database(settings.db_dir)
    refresh(settings, db, fetch=no_fetch)
    path = db.path
    db.close()

    restarted = Database(settings.db_dir)
    assert restarted.open_latest() is True
    assert restarted.path == path
    restarted.close()
