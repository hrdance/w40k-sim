"""Turn the raw Wahapedia CSV rows into clean Python objects.

Everything in the export is text: "6\"" for movement, "3+" for saves, "-" for
missing values, HTML in descriptions. This module is the only place that
knows about those quirks. Rows that can't be understood are skipped and
reported in ParsedExport.warnings rather than failing the whole import.
"""

import csv
import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from w40k.engine.dice import DiceExpr


@dataclass
class ParsedModel:
    line: int
    name: str
    movement: int | None
    toughness: int
    save: int
    inv_save: int | None
    inv_save_note: str | None
    wounds: int
    leadership: int | None
    obj_control: int | None
    base_size: str | None


@dataclass
class ParsedKeyword:
    name: str
    value: str | None
    target: str | None
    condition: str | None
    raw: str


@dataclass
class ParsedWeapon:
    group_line: int
    name: str
    profile: str | None
    type: str
    range: int | None
    attacks: str
    skill: int | None
    strength: int
    ap: int
    damage: str
    keywords: list[ParsedKeyword] = field(default_factory=list)


@dataclass
class ParsedUnit:
    id: str
    faction_id: str
    name: str
    role: str | None
    link: str | None
    models: list[ParsedModel] = field(default_factory=list)
    weapons: list[ParsedWeapon] = field(default_factory=list)
    keywords: list[tuple[str, bool]] = field(default_factory=list)  # (keyword, is_faction)
    costs: list[tuple[int, int]] = field(default_factory=list)      # (models, points)


@dataclass
class ParsedExport:
    source_stamp: str
    factions: list[tuple[str, str]]  # (id, name)
    units: list[ParsedUnit]
    warnings: list[str]


# --- Reading files ---------------------------------------------------------

def read_table(csv_dir: Path, name: str) -> list[dict[str, str]]:
    """Read one export file. Handles the BOM and the trailing "|" on each row."""
    with open(csv_dir / f"{name}.csv", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="|", quoting=csv.QUOTE_NONE)
        return [
            {k: (v or "").strip() for k, v in row.items() if k}
            for row in reader
        ]


def read_stamp(csv_dir: Path) -> str:
    rows = read_table(csv_dir, "Last_update")
    return rows[0]["last_update"] if rows else ""


# --- Value helpers ---------------------------------------------------------

_LEADING_INT = re.compile(r"^-?\d+")


def to_int(text: str) -> int | None:
    """Leading integer of a stat: '6"' -> 6, '3+' -> 3, '4*' -> 4, '-' -> None."""
    m = _LEADING_INT.match(text.strip())
    return int(m[0]) if m else None


def strip_html(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def to_dice(text: str) -> str | None:
    """Normalise a dice value ('d6+1' -> 'D6+1'), or None if it isn't one."""
    try:
        return str(DiceExpr.parse(text))
    except ValueError:
        return None


_ANTI = re.compile(r"anti-(.+?)\s+(\d\+)")
_WITH_VALUE = re.compile(r"(.+?)\s+(\d*d\d+(?:\+\d+)?|\d+\+?)")


def parse_keyword(token: str) -> ParsedKeyword:
    """Parse one weapon ability, e.g. "Sustained Hits D3", "Anti-Infantry 4+",
    "Lethal Hits: non-monster/vehicle"."""
    raw = token.strip()
    text = raw.lower()
    condition = None
    if ":" in text:
        text, condition = (part.strip() for part in text.split(":", 1))

    if m := _ANTI.fullmatch(text):
        return ParsedKeyword("anti", m[2], m[1], condition, raw)
    if m := _WITH_VALUE.fullmatch(text):
        return ParsedKeyword(m[1], m[2].upper(), None, condition, raw)
    return ParsedKeyword(text, None, None, condition, raw)


def parse_keywords(description: str) -> list[ParsedKeyword]:
    tokens = (t for t in strip_html(description).split(","))
    return [parse_keyword(t) for t in tokens if t.strip()]


# --- Tables ----------------------------------------------------------------

def _parse_models(rows: list[dict[str, str]], unit: ParsedUnit, warnings: list[str]) -> None:
    for r in rows:
        toughness, save, wounds = to_int(r["T"]), to_int(r["Sv"]), to_int(r["W"])
        if toughness is None or save is None or wounds is None:
            warnings.append(f"{unit.name}: skipped model {r['name']!r} (missing T/Sv/W)")
            continue
        note = r.get("inv_sv_descr", "").lstrip("* ").strip() or None
        unit.models.append(ParsedModel(
            line=to_int(r["line"]) or 0,
            name=r["name"],
            movement=to_int(r["M"]),
            toughness=toughness,
            save=save,
            inv_save=to_int(r["inv_sv"]),
            inv_save_note=note,
            wounds=wounds,
            leadership=to_int(r["Ld"]),
            obj_control=to_int(r["OC"]),
            base_size=r.get("base_size") or None,
        ))


def _parse_weapons(rows: list[dict[str, str]], unit: ParsedUnit, warnings: list[str]) -> None:
    # Profiles of one weapon are consecutive rows; line_in_wargear restarts at
    # 1 for each new weapon. Group them so we know which ones are multi-mode.
    groups: list[list[dict[str, str]]] = []
    for r in sorted(rows, key=lambda r: to_int(r["line"]) or 0):
        if not groups or r.get("line_in_wargear") in ("", "1"):
            groups.append([])
        groups[-1].append(r)

    for group in groups:
        group_line = to_int(group[0]["line"]) or 0
        for r in group:
            wtype = r["type"].lower()
            if wtype not in ("ranged", "melee"):
                continue  # non-weapon wargear, e.g. shields, has no profile

            name, profile = r["name"], None
            if len(group) > 1 and " - " in name:
                name, profile = name.rsplit(" - ", 1)

            attacks, damage = to_dice(r["A"]), to_dice(r["D"])
            strength = to_int(r["S"])
            if attacks is None or damage is None or strength is None:
                warnings.append(f"{unit.name}: skipped weapon {r['name']!r} "
                                f"(A={r['A']!r}, S={r['S']!r}, D={r['D']!r})")
                continue

            unit.weapons.append(ParsedWeapon(
                group_line=group_line,
                name=name,
                profile=profile,
                type=wtype,
                range=to_int(r["range"]),
                attacks=attacks,
                skill=to_int(r["BS_WS"]),
                strength=strength,
                ap=to_int(r["AP"]) or 0,
                damage=damage,
                keywords=parse_keywords(r.get("description", "")),
            ))


def _group_by_unit(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    out: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        out.setdefault(r["datasheet_id"], []).append(r)
    return out


def parse_export(csv_dir: Path) -> ParsedExport:
    warnings: list[str] = []
    factions = [(r["id"], r["name"]) for r in read_table(csv_dir, "Factions")]
    faction_ids = {fid for fid, _ in factions}

    models = _group_by_unit(read_table(csv_dir, "Datasheets_models"))
    weapons = _group_by_unit(read_table(csv_dir, "Datasheets_wargear"))
    keywords = _group_by_unit(read_table(csv_dir, "Datasheets_keywords"))
    costs = _group_by_unit(read_table(csv_dir, "Datasheets_models_cost"))

    units: list[ParsedUnit] = []
    for r in read_table(csv_dir, "Datasheets"):
        if r["faction_id"] not in faction_ids:
            warnings.append(f"{r['name']}: skipped, unknown faction {r['faction_id']!r}")
            continue
        unit = ParsedUnit(
            id=r["id"],
            faction_id=r["faction_id"],
            name=r["name"],
            role=r.get("role") or None,
            link=r.get("link") or None,
        )
        _parse_models(models.get(unit.id, []), unit, warnings)
        _parse_weapons(weapons.get(unit.id, []), unit, warnings)

        # The same keyword can be listed per model; keep each one once.
        seen_kw: dict[str, bool] = {}
        for k in keywords.get(unit.id, []):
            seen_kw.setdefault(k["keyword"], k.get("is_faction_keyword") == "true")
        unit.keywords = list(seen_kw.items())

        # Cost rows are duplicated in the export, and include header rows.
        seen_cost: dict[int, int] = {}
        for c in costs.get(unit.id, []):
            n, pts = to_int(c["description"]), to_int(c.get("cost", ""))
            if n is not None and pts is not None:
                seen_cost.setdefault(n, pts)
        unit.costs = sorted(seen_cost.items())

        units.append(unit)

    return ParsedExport(read_stamp(csv_dir), factions, units, warnings)
