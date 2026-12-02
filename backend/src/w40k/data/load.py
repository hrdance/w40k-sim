"""Build a fresh SQLite database from the downloaded CSVs.

The database is written to a temporary name and only renamed to its final
path once it's complete and passes a sanity check, so a failed import never
leaves a half-built file where the app might pick it up.

To build by hand, from backend/:
    uv run python -m w40k.data.load
"""

import argparse
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from w40k.config import Settings
from w40k.data.parse import parse_export
from w40k.db.models import (
    Base, DefaultWargear, Faction, ImportInfo, Unit, UnitAbility, UnitComposition, UnitCost, UnitKeyword,
    UnitModel, Weapon, WeaponKeyword, SCHEMA_VERSION,
)

log = logging.getLogger(__name__)


class LoadError(Exception):
    pass


@dataclass
class ImportSummary:
    source_stamp: str
    factions: int
    units: int
    weapons: int
    warnings: list[str]


def build_database(csv_dir: Path, db_path: Path) -> ImportSummary:
    export = parse_export(csv_dir)
    if not export.units:
        raise LoadError(f"No units parsed from {csv_dir}")

    tmp = db_path.with_name(db_path.name + ".building")
    tmp.unlink(missing_ok=True)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(f"sqlite:///{tmp.as_posix()}")
    try:
        Base.metadata.create_all(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION}")
        with Session(engine) as s, s.begin():
            s.add_all(Faction(id=fid, name=name) for fid, name in export.factions)
            s.add_all(_to_row(u) for u in export.units)
            s.add(ImportInfo(
                source_stamp=export.source_stamp,
                imported_at=datetime.now(UTC),
                unit_count=len(export.units),
            ))

        with Session(engine) as s:
            units = s.scalar(select(func.count()).select_from(Unit))
            weapons = s.scalar(select(func.count()).select_from(Weapon))
        if units != len(export.units):
            raise LoadError(f"Expected {len(export.units)} units, database has {units}")
    except Exception:
        engine.dispose()
        tmp.unlink(missing_ok=True)
        raise
    engine.dispose()

    tmp.replace(db_path)
    return ImportSummary(export.source_stamp, len(export.factions), units, weapons or 0,
                         export.warnings)


def _to_row(u) -> Unit:
    return Unit(
        id=u.id, faction_id=u.faction_id, name=u.name, role=u.role, link=u.link, loadout=u.loadout,
        models=[UnitModel(**vars(m)) for m in u.models],
        weapons=[
            Weapon(
                **{k: v for k, v in vars(w).items() if k != "keywords"},
                keywords=[WeaponKeyword(**vars(k)) for k in w.keywords],
            )
            for w in u.weapons
        ],
        keywords=[UnitKeyword(keyword=k, is_faction_keyword=f) for k, f in u.keywords],
        costs=[UnitCost(models=n, points=p) for n, p in u.costs],
        default_wargear=[DefaultWargear(**vars(d)) for d in u.default_wargear],
        composition=[UnitComposition(size=n, model_line=line, count=c) for n, line, c in u.composition],
        abilities=[UnitAbility(**vars(a)) for a in u.abilities],
    )


def main() -> None:
    from w40k.db.session import Database

    settings = Settings.from_env()
    parser = argparse.ArgumentParser(description="Build the unit database from downloaded CSVs")
    parser.add_argument("--csv", type=Path, default=settings.csv_dir)
    args = parser.parse_args()

    path = Database(settings.db_dir).new_db_path()
    summary = build_database(args.csv, path)
    print(f"Built {path} from export {summary.source_stamp}: {summary.factions} factions, "
          f"{summary.units} units, {summary.weapons} weapon profiles, "
          f"{len(summary.warnings)} warnings")
    for w in summary.warnings:
        print("  warning:", w)


if __name__ == "__main__":
    main()
