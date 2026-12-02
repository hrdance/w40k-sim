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
class ParsedLoadoutItem:
    """One weapon a model carries by default, from the datasheet's loadout."""
    model_line: int | None   # None = every model in the unit
    group_line: int | None   # the matching weapon's group_line; None = no match
    count: int
    raw_name: str


@dataclass
class ParsedAbility:
    """A core ability on a datasheet, e.g. Stealth or Feel No Pain 5+."""
    name: str
    parameter: str | None    # e.g. "5+" for Feel No Pain
    model: str | None        # None = every model in the unit; else only this model


@dataclass
class ParsedUnit:
    id: str
    faction_id: str
    name: str
    role: str | None
    link: str | None
    loadout: str | None = None   # the loadout as plain text, one line per section
    models: list[ParsedModel] = field(default_factory=list)
    weapons: list[ParsedWeapon] = field(default_factory=list)
    keywords: list[tuple[str, bool]] = field(default_factory=list)  # (keyword, is_faction)
    costs: list[tuple[int, int]] = field(default_factory=list)      # (models, points)
    default_wargear: list[ParsedLoadoutItem] = field(default_factory=list)
    # For each unit size, how many of each model profile: (size, model_line, count)
    composition: list[tuple[int, int, int]] = field(default_factory=list)
    abilities: list[ParsedAbility] = field(default_factory=list)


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


# Multi-profile weapons are named "Plasma gun - standard"; the real export
# uses an en dash, the test fixtures a hyphen.
_PROFILE_SEP = re.compile(r"\s+[-–]\s+")


def _parse_weapons(rows: list[dict[str, str]], unit: ParsedUnit, warnings: list[str]) -> None:
    groups: list[list[dict[str, str]]] = []
    if all(to_int(r["line"]) is not None for r in rows):
        # Profiles of one weapon are consecutive rows; line_in_wargear restarts
        # at 1 for each new weapon. Group them so we know which are multi-mode.
        for r in sorted(rows, key=lambda r: to_int(r["line"]) or 0):
            if not groups or r.get("line_in_wargear") in ("", "1"):
                groups.append([])
            groups[-1].append(r)
    else:
        # Some datasheets have no line numbers and line_in_wargear is always 1,
        # with a weapon's profiles not always adjacent. Number the rows in file
        # order and group profiles by the name before the dash instead.
        by_base: dict[str, list[dict[str, str]]] = {}
        for i, r in enumerate(rows, 1):
            base = _PROFILE_SEP.split(r["name"])[0].lower()
            by_base.setdefault(base, []).append({**r, "line": str(i)})
        groups = list(by_base.values())

    for group in groups:
        group_line = to_int(group[0]["line"]) or 0
        for r in group:
            wtype = r["type"].lower()
            if wtype not in ("ranged", "melee"):
                continue  # non-weapon wargear, e.g. shields, has no profile

            name, profile = r["name"], None
            if len(group) > 1 and (parts := _PROFILE_SEP.split(name)) and len(parts) > 1:
                name, profile = " - ".join(parts[:-1]), parts[-1]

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


# Loadouts are prose, e.g.
#   <b>The Squad Leader is equipped with:</b> 1 bolt pistol; 1 power sword.
#   <br><br><b>Every Trooper is equipped with:</b> 1 lasgun.
# Each section is on its own line once the HTML is gone: a heading naming
# which models it covers, then a ";"-separated list of "[count] name".

_EQUIPPED = re.compile(r"^(.*?)\s+(?:is|are)(?:\s+both)?\s+equipped\s+with:\s*(.*)$", re.I)
_ALL_MODELS = re.compile(r"(?:this|every|each)\s+(?:model|unit)(?:\s+in\s+this\s+unit)?", re.I)
_HEADING_PREFIX = re.compile(r"^(?:the|every(?:\s+other)?|each|an?|one|\d+(?:\s+other)?)\s+", re.I)
_HEADING_SUFFIX = re.compile(r"\s+models?$", re.I)
_LEADING_COUNT = re.compile(r"^(\d+)\s*x?\s+", re.I)
_NOTHING = {"nothing", "none", "no weapons"}


def loadout_text(text: str) -> str | None:
    """Loadout HTML as plain text, one line per section."""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    lines = (strip_html(line) for line in text.split("\n"))
    return "\n".join(line for line in lines if line) or None


def _singular(word: str) -> str:
    if word.endswith("men"):
        return word[:-3] + "man"  # Guardsmen
    if word.endswith("s") and len(word) > 3:
        return word[:-1]
    return word


def _name_keys(name: str) -> list[str]:
    """Ways a weapon name might be written: case and apostrophes vary, and
    loadouts use plurals ("2 lascannons") and the odd stray space."""
    key = " ".join(name.lower().replace("’", "'").split())
    # Singular forms: of the last word ("lascannons") and of every word
    # ("Sisters Repentia" vs "Sister Repentia").
    keys = [key]
    for suffix in ("es", "s"):
        if key.endswith(suffix):
            keys.append(key[: -len(suffix)])
    keys.append(" ".join(_singular(w) for w in key.split()))
    keys += [k.replace(" ", "").replace("-", "") for k in list(keys)]
    return keys


def _model_lines(heading: str, unit: ParsedUnit) -> list[int | None] | None:
    """Which model profiles a heading covers: [None] for every model, or the
    matching lines. None if the heading names models we can't find."""
    heading = heading.strip()
    if _ALL_MODELS.fullmatch(heading):
        return [None]
    if len(unit.models) == 1:
        return [None]  # only one profile, so whoever it names, it's them

    by_name: dict[str, int] = {}
    for m in unit.models:
        for k in _name_keys(m.name):
            by_name.setdefault(k, m.line)

    def find(part: str) -> int | None:
        part = _HEADING_SUFFIX.sub("", _HEADING_PREFIX.sub("", part.strip()))
        return next((by_name[k] for k in _name_keys(part) if k in by_name), None)

    if (line := find(heading)) is not None:
        return [line]
    # "The Master of Ordnance and Officer of the Fleet", "X, Y and Z"
    lines = [find(p) for p in re.split(r",\s*|\s+and\s+", heading)]
    if lines and all(line is not None for line in lines):
        return lines
    return None


def _parse_loadout(wargear: list[dict[str, str]], unit: ParsedUnit, warnings: list[str]) -> None:
    """Fill unit.default_wargear from unit.loadout. Needs models and weapons
    parsed first, to match names against."""
    weapon_by_name: dict[str, int] = {}
    for w in unit.weapons:
        for k in _name_keys(w.name):
            weapon_by_name.setdefault(k, w.group_line)
    # Wargear rows that aren't weapons (shields, hulls), or were skipped as
    # broken (already warned about): expected in a loadout, nothing to link.
    other_wargear = {k for r in wargear for part in _PROFILE_SEP.split(r["name"])[:1]
                     for k in _name_keys(part)}

    for line in (unit.loadout or "").split("\n"):
        if not (m := _EQUIPPED.match(line)):
            continue  # designer's notes, leader rules, etc.
        model_lines = _model_lines(m[1], unit)
        if model_lines is None:
            warnings.append(f"{unit.name}: loadout names unknown models {m[1]!r}")
            continue

        def lookup(name: str) -> int | None:
            return next((weapon_by_name[k] for k in _name_keys(name) if k in weapon_by_name), None)

        items = re.split(r"\.(?:\s|$)", m[2], maxsplit=1)[0].split(";")
        # A few lists use commas instead: "scything talons, gaping maw".
        items = [part for item in items
                 for part in ([item] if "," not in item or lookup(item) is not None
                              else item.split(","))]
        for item in items:
            item = item.strip().rstrip(".").strip()
            if not item or item.lower() in _NOTHING:
                continue
            count = 1
            if c := _LEADING_COUNT.match(item):
                count, item = int(c[1]), item[c.end():]

            group_line = lookup(item)
            if group_line is None:
                if any(k in other_wargear for k in _name_keys(item)):
                    continue
                warnings.append(f"{unit.name}: loadout weapon {item!r} not found")
            for model_line in model_lines:
                unit.default_wargear.append(
                    ParsedLoadoutItem(model_line, group_line, count, item))


# Unit composition rows look like "1 Intercessor Sergeant model" and
# "4-9 Intercessor models", one per line. Some units list alternatives instead:
# "1 Sergeant and 9 Troopers" / "OR" / "2 Sergeants and 18 Troopers".

_COMPOSITION_PART = re.compile(r"^(\d+)(?:\s*[-–]\s*(\d+))?\s+(.+)$")
_ALTERNATIVE_SEP = re.compile(r"^(?:or|one of the following:?)$", re.I)


def _composition_model_line(name: str, unit: ParsedUnit) -> int | None:
    """Match a composition entry to a model profile. Falls back to one name
    containing the other, for profiles shared by several kinds of model:
    "Grenadier Sergeant" uses the GRENADIER profile, "Gun Servitors" the
    "Combat Servitors and Gun Servitors" one."""
    if len(unit.models) == 1:
        return unit.models[0].line
    name = re.sub(r"\s+models?$", "", name.rstrip("* "), flags=re.I)
    keys = _name_keys(name)
    for m in unit.models:
        if any(k in _name_keys(m.name) for k in keys):
            return m.line
    plain = keys[-1]  # last key: no spaces or dashes, so substrings line up
    for m in unit.models:
        other = _name_keys(m.name)[-1]
        if other in plain or plain in other:
            return m.line
    return None


def _parse_composition_line(text: str) -> list[tuple[str, int, int]] | None:
    """ "1 Sergeant and 9 Troopers" -> [("Sergeant", 1, 1), ("Troopers", 9, 9)].
    None if the line isn't a list of counted models."""
    text = re.split(r"\s+[–-]\s+", text)[0]  # drop " - EPIC HERO"
    pieces: list[str] = []
    for piece in re.split(r",\s*|\s+and\s+", text):
        if pieces and not piece[:1].isdigit():
            pieces[-1] += f" and {piece}"  # a name with "and" in it
        else:
            pieces.append(piece)
    parts = []
    for piece in pieces:
        if not (m := _COMPOSITION_PART.match(piece.strip())):
            return None
        low = int(m[1])
        parts.append((m[3].strip(), low, int(m[2] or low)))
    return parts


def _counts_for_size(parts: list[tuple[int, int, int]], size: int) -> dict[int, int] | None:
    """Model counts for a unit of `size` from (model_line, min, max) parts, or
    None if this composition can't make that size. Bigger units scale every
    part when they can (10 Boyz = 1 Nob + 9 Boys, 20 = 2 Nobs + 18 Boys),
    otherwise the extra models go to the last part that has room (the rank
    and file are listed last)."""
    lows = sum(lo for _, lo, _ in parts)
    if not lows <= size <= sum(hi for _, _, hi in parts):
        return None
    if size % lows == 0 and all(lo * (size // lows) <= hi for _, lo, hi in parts):
        chosen = [lo * (size // lows) for _, lo, _ in parts]
    else:
        chosen = [lo for _, lo, _ in parts]
        spare = size - lows
        for i in reversed(range(len(parts))):
            add = min(spare, parts[i][2] - chosen[i])
            chosen[i] += add
            spare -= add
    counts: dict[int, int] = {}
    for (line, _, _), n in zip(parts, chosen):
        counts[line] = counts.get(line, 0) + n
    return counts


def _parse_composition(rows: list[dict[str, str]], unit: ParsedUnit, warnings: list[str]) -> None:
    lines = [strip_html(r["description"]) for r in sorted(rows, key=lambda r: to_int(r["line"]) or 0)]
    lines = [line for line in lines if line]
    if not lines:
        return

    # With "OR" between them each line is a whole unit; otherwise the lines
    # together are one unit.
    if any(_ALTERNATIVE_SEP.match(line) for line in lines):
        groups = [[line] for line in lines if not _ALTERNATIVE_SEP.match(line)]
    else:
        groups = [lines]

    alternatives: list[list[tuple[int, int, int]]] = []
    for group in groups:
        parts = []
        for line in group:
            parsed = _parse_composition_line(line)
            if parsed is None:
                if line.endswith("*") or line.startswith("*"):
                    continue  # footnote
                warnings.append(f"{unit.name}: can't read unit composition {line!r}")
                return
            for name, low, high in parsed:
                model_line = _composition_model_line(name, unit)
                if model_line is None:
                    warnings.append(f"{unit.name}: unit composition names unknown model {name!r}")
                    return
                parts.append((model_line, low, high))
        if parts:
            alternatives.append(parts)

    if not alternatives:
        return
    # Without points costs, fall back to the smallest size.
    sizes = [n for n, _ in unit.costs] or [sum(lo for _, lo, _ in alternatives[0])]
    for size in sizes:
        counts = next((c for a in alternatives if (c := _counts_for_size(a, size))), None)
        if counts is None:
            warnings.append(f"{unit.name}: unit composition doesn't allow {size} models")
            continue
        unit.composition += [(size, line, n) for line, n in sorted(counts.items())]


def _parse_abilities(rows: list[dict[str, str]], names: dict[str, str], unit: ParsedUnit,
                     warnings: list[str]) -> None:
    """Core abilities only, e.g. Stealth. Their names come from Abilities.csv;
    datasheet-specific abilities are free text and aren't modelled."""
    seen: set[tuple[str, str | None, str | None]] = set()
    for r in rows:
        if r.get("type") != "Core":
            continue
        name = names.get(r.get("ability_id", ""))
        if name is None:
            warnings.append(f"{unit.name}: unknown core ability {r.get('ability_id')!r}")
            continue
        key = (name, r.get("parameter") or None, r.get("model") or None)
        if key not in seen:
            seen.add(key)
            unit.abilities.append(ParsedAbility(*key))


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
    compositions = _group_by_unit(read_table(csv_dir, "Datasheets_unit_composition"))
    abilities = _group_by_unit(read_table(csv_dir, "Datasheets_abilities"))
    ability_names = {r["id"]: r["name"] for r in read_table(csv_dir, "Abilities")}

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
            loadout=loadout_text(r.get("loadout", "")),
        )
        _parse_models(models.get(unit.id, []), unit, warnings)
        _parse_weapons(weapons.get(unit.id, []), unit, warnings)
        _parse_loadout(weapons.get(unit.id, []), unit, warnings)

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
        _parse_composition(compositions.get(unit.id, []), unit, warnings)
        _parse_abilities(abilities.get(unit.id, []), ability_names, unit, warnings)

        units.append(unit)

    return ParsedExport(read_stamp(csv_dir), factions, units, warnings)
