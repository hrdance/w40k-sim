"""App settings, read from environment variables."""

import os
from dataclasses import dataclass
from pathlib import Path

# backend/data/ - git-ignored; holds downloaded CSVs and built databases.
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@dataclass(frozen=True)
class Settings:
    data_dir: Path = DEFAULT_DATA_DIR
    refresh_enabled: bool = True
    refresh_hours: float = 24
    # Where the built database is shared between machines, e.g.
    # "s3://w40k-sim-data/unit-db". Unset (the default) means local only.
    db_s3_uri: str | None = None

    @property
    def csv_dir(self) -> Path:
        return self.data_dir / "raw" / "csv"

    @property
    def db_dir(self) -> Path:
        return self.data_dir / "db"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data_dir=Path(os.environ.get("W40K_DATA_DIR", DEFAULT_DATA_DIR)),
            refresh_enabled=os.environ.get("W40K_REFRESH_ENABLED", "true").lower() != "false",
            refresh_hours=float(os.environ.get("W40K_REFRESH_HOURS", 24)),
            db_s3_uri=os.environ.get("W40K_DB_S3_URI") or None,
        )
