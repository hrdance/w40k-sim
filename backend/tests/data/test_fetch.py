import pytest

from w40k.data.fetch import BASE_URL, DATA_FILES, STAMP_FILE, FetchError, fetch_all

STAMP_V1 = "﻿last_update|\r\n2026-11-23 01:43:36|\r\n".encode()
STAMP_V2 = "﻿last_update|\r\n2026-11-30 09:00:00|\r\n".encode()


class FakeSite:
    """Stands in for wahapedia.ru: serves canned bytes and records requests."""

    def __init__(self, stamp: bytes, broken: str | None = None):
        self.stamp = stamp
        self.broken = broken
        self.requested: list[str] = []

    def get(self, url: str) -> bytes:
        self.requested.append(url)
        name = url.removeprefix(BASE_URL)
        if name == STAMP_FILE:
            return self.stamp
        if name == self.broken:
            return b"<html>502 Bad Gateway</html>"
        return f"id|name|\n1|{name}|\n".encode()


def run(tmp_path, site, **kwargs):
    return fetch_all(tmp_path, get=site.get, sleep=lambda _: None, log=lambda _: None, **kwargs)


def test_first_run_downloads_everything(tmp_path):
    site = FakeSite(STAMP_V1)
    assert run(tmp_path, site) is True
    for name in DATA_FILES + [STAMP_FILE]:
        assert (tmp_path / name).exists()
    assert (tmp_path / "Datasheets.csv").read_text() == "id|name|\n1|Datasheets.csv|\n"
    assert not list(tmp_path.glob("*.tmp"))


def test_skips_when_stamp_unchanged(tmp_path):
    run(tmp_path, FakeSite(STAMP_V1))
    site = FakeSite(STAMP_V1)
    assert run(tmp_path, site) is False
    assert site.requested == [BASE_URL + STAMP_FILE]


def test_downloads_when_stamp_changes(tmp_path):
    run(tmp_path, FakeSite(STAMP_V1))
    assert run(tmp_path, FakeSite(STAMP_V2)) is True
    assert (tmp_path / STAMP_FILE).read_bytes() == STAMP_V2


def test_force_downloads_even_if_unchanged(tmp_path):
    run(tmp_path, FakeSite(STAMP_V1))
    site = FakeSite(STAMP_V1)
    assert run(tmp_path, site, force=True) is True
    assert len(site.requested) == 1 + len(DATA_FILES)


def test_failure_keeps_old_files_and_stamp(tmp_path):
    run(tmp_path, FakeSite(STAMP_V1))
    before = (tmp_path / "Factions.csv").read_bytes()

    with pytest.raises(FetchError, match="Datasheets_wargear.csv"):
        run(tmp_path, FakeSite(STAMP_V2, broken="Datasheets_wargear.csv"))

    # Nothing was replaced, no temp files left, and the next run will retry.
    assert (tmp_path / "Factions.csv").read_bytes() == before
    assert (tmp_path / STAMP_FILE).read_bytes() == STAMP_V1
    assert not list(tmp_path.glob("*.tmp"))
