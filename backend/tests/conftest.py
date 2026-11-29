import shutil
from pathlib import Path

import pytest

from w40k.config import Settings

FIXTURE_CSV = Path(__file__).parent / "fixtures" / "wahapedia"


@pytest.fixture
def settings(tmp_path) -> Settings:
    """Settings pointing at a temporary data folder seeded with fixture CSVs."""
    s = Settings(data_dir=tmp_path / "data", refresh_enabled=False)
    shutil.copytree(FIXTURE_CSV, s.csv_dir)
    return s


def no_fetch(out_dir, **kwargs) -> bool:
    """Stands in for fetch_all: the fixture CSVs are already in place."""
    return False
