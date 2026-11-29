"""Download the Wahapedia 11th edition data export.

The export is a set of "|"-separated CSV files, documented in the spec at
https://wahapedia.ru/wh40k11ed/the-rules/data-export. Files are saved to
backend/data/raw/csv/, which is git-ignored: we don't redistribute the data.

Usually run by the API's refresh loop (w40k.data.refresh). To run by hand,
from backend/:
    uv run python -m w40k.data.fetch            # download if the export changed
    uv run python -m w40k.data.fetch --force    # download regardless
"""

import argparse
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path

from w40k.config import Settings

BASE_URL = "https://wahapedia.ru/wh40k11ed/"
USER_AGENT = "w40k-sim-importer"

# Wahapedia stamps each export with this file. We download it first, and only
# fetch everything else if it differs from our local copy.
STAMP_FILE = "Last_update.csv"

DATA_FILES = [
    "Factions.csv",
    "Source.csv",
    "Datasheets.csv",
    "Datasheets_abilities.csv",
    "Datasheets_keywords.csv",
    "Datasheets_models.csv",
    "Datasheets_options.csv",
    "Datasheets_wargear.csv",
    "Datasheets_unit_composition.csv",
    "Datasheets_models_cost.csv",
    "Datasheets_stratagems.csv",
    "Datasheets_enhancements.csv",
    "Datasheets_detachment_abilities.csv",
    "Datasheets_leader.csv",
    "Stratagems.csv",
    "Abilities.csv",
    "Enhancements.csv",
    "Enhancements_wargear.csv",
    "Detachment_abilities.csv",
    "Detachments.csv",
    "Detachments_chapter_dp.csv",
]

# A function that takes a URL and returns the response body. Tests pass in a
# fake one so they never touch the network.
Downloader = Callable[[str], bytes]


class FetchError(Exception):
    pass


def download(url: str, timeout: float = 30) -> bytes:
    """GET a URL and return the body. Raises on HTTP errors."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def check_csv(name: str, body: bytes) -> None:
    """Guard against saving an HTML error page or an empty file as data."""
    try:
        header = body.decode("utf-8-sig").split("\n", 1)[0]
    except UnicodeDecodeError as e:
        raise FetchError(f"{name}: not UTF-8 text") from e
    if "|" not in header or header.lstrip().startswith("<"):
        raise FetchError(f"{name}: doesn't look like a '|'-separated CSV: {header[:80]!r}")


def fetch_all(
    out_dir: Path,
    *,
    force: bool = False,
    delay: float = 1.0,
    get: Downloader = download,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = print,
) -> bool:
    """Download the export into out_dir. Returns True if files were updated.

    Files are first written as .tmp and only renamed into place once every
    download has succeeded, so a failure halfway never leaves a mix of old
    and new files. The stamp file is written last for the same reason.
    """
    out_dir.mkdir(parents=True, exist_ok=True)

    remote_stamp = get(BASE_URL + STAMP_FILE)
    check_csv(STAMP_FILE, remote_stamp)
    local_stamp_path = out_dir / STAMP_FILE

    if not force and local_stamp_path.exists() and local_stamp_path.read_bytes() == remote_stamp:
        log(f"Up to date (export stamped {_stamp_text(remote_stamp)}).")
        return False

    log(f"Downloading export stamped {_stamp_text(remote_stamp)} to {out_dir}")
    tmp_paths: list[tuple[Path, Path]] = []
    try:
        for i, name in enumerate(DATA_FILES):
            if i:
                sleep(delay)  # be polite to a free, single-person site
            body = get(BASE_URL + name)
            check_csv(name, body)
            tmp = out_dir / (name + ".tmp")
            tmp.write_bytes(body)
            tmp_paths.append((tmp, out_dir / name))
            log(f"  {name:<40} {len(body) / 1024:>8.1f} KB")
    except Exception:
        for tmp, _ in tmp_paths:
            tmp.unlink(missing_ok=True)
        raise

    for tmp, final in tmp_paths:
        tmp.replace(final)
    local_stamp_path.write_bytes(remote_stamp)
    log(f"Done: {len(DATA_FILES)} files.")
    return True


def _stamp_text(stamp: bytes) -> str:
    # The file is a header line then one value, e.g. "2026-11-23 01:43:36|"
    lines = stamp.decode("utf-8-sig").strip().splitlines()
    return lines[-1].strip("|") if lines else "unknown"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=Settings.from_env().csv_dir, help="output folder")
    parser.add_argument("--force", action="store_true", help="download even if unchanged")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    args = parser.parse_args()
    fetch_all(args.out, force=args.force, delay=args.delay)


if __name__ == "__main__":
    main()
