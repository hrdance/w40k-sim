# w40k-sim: project plan

A web app for simulating Warhammer 40k combat. You pick an attacking unit and
its wargear, pick a target unit, and get the expected damage. Later versions add
the full damage distribution. It is a learning project covering API design,
data modelling, probability, testing and AWS deployment.

## Stack

| Layer    | Choice                                        |
|----------|-----------------------------------------------|
| Engine   | Pure Python, no web or DB dependencies        |
| Backend  | FastAPI + Pydantic (picked over Django/Flask) |
| Database | SQLite (read-only unit data, rebuilt on refresh), SQLAlchemy |
| Frontend | React + TypeScript + Vite, TanStack Query     |
| Hosting  | CloudFront at w40k.harry.dance: S3 (frontend), Lambda (API + daily data refresh) |
| Infra    | Terraform (`infra/terraform/`)                |
| Tooling  | uv, pytest, GitHub Actions; later ruff, mypy  |

**Why Lambda:** App Runner closed to new customers in April 2026, and an
always-on container (ECS Express Mode, about £25–30/month) or EC2 instance
(about £8–10/month) mostly pays for idle time at this traffic. Lambda costs
under £1/month. The trade-off is a 1–3 s cold start after the app has been
idle. The same FastAPI app runs locally with uvicorn and on Lambda through
Mangum, so moving to a container later needs no code change.

**Why FastAPI:** the frontend is React talking to a JSON API, so Django's
templates and forms would go unused. Pydantic suits rules data, and the
generated OpenAPI docs help the frontend. The engine doesn't depend on the
framework, so this choice is easy to revisit.

## Key design rule

The damage engine (`backend/src/w40k/engine/`) takes plain dataclasses and
returns numbers. It never imports FastAPI, SQLAlchemy or Pydantic. A
`services/` layer translates database rows into engine inputs, and the API
routers stay thin. This keeps the engine easy to test by hand calculation.

## Rules target

**11th edition.** The engine's first pass was written against 10th edition, so
check each rule below against the official Games Workshop core rules before
building on it. The notes on what changed come from community summaries, not
the rulebook itself.

The attack sequence is:

1. Number of attacks
2. Hit roll (weapon skill). **Changed:** cover now worsens the attacker's BS
   by 1 rather than improving the save (checked: 13.08).
3. Wound roll (strength vs toughness). No change reported; confirm the
   wound table.
4. Save: one roll per wound, which passes if it beats either the armour save
   (worsened by AP) or the invulnerable save. In practice this is the same as
   using the better of the two.
5. Damage, then Feel No Pain, rolled per point of damage.

Other 11th edition changes to check before modelling them:

- **Save allocation in groups:** hits are assigned to models or groups
  before saving. This matters for the Monte Carlo engine's damage allocation.
- **Lethal Hits** and **Devastating Wounds:** settled from Core Rules 24.23
  and 24.10; see `docs/rules-assumptions.md`.
- **Command Re-roll:** can now be used on a save roll.

Record each decision in `docs/rules-assumptions.md`, citing the rulebook
section.

## Engine approaches

1. **Analytical expected value:** fast and deterministic, and easy to check
   against hand calculations. It is
   `attacks × P(hit) × P(wound) × P(failed save) × damage`.
2. **Monte Carlo simulation:** gives a distribution (chance to kill N models,
   to wipe the unit) and handles damage allocation and overkill. The analytical
   engine acts as its test oracle.

## Data

Unit data comes from Wahapedia's 11th edition CSV export (credit: "powered by
Wahapedia"). BSData was taken down in November 2026. The raw files and built
databases live in `backend/data/`, which is git-ignored, so the data is never
redistributed.

How it flows (`backend/src/w40k/data/`):

1. `fetch.py` downloads the export, skipping it if `Last_update.csv` is unchanged.
2. `parse.py` turns the text rows into clean dataclasses and reports rows it
   can't understand as warnings.
3. `load.py` builds a brand-new SQLite file, checks it, then renames it into
   place. No migrations are needed because the file is always built fresh.
4. `refresh.py` runs this inside the API: once at startup, then every
   `W40K_REFRESH_HOURS` (default 24). The API serves the old file until the
   new one is ready, then switches.

User-created data, such as saved loadouts, would need a separate writable
database: Postgres on RDS, with Alembic migrations.

## Build order

0. **Proof of concept (done):** the basic engine behind `POST /api/expected-damage`,
   and a one-page React calculator with hardcoded bolt rifle vs Intercessor presets
1. Damage engine with tests, using hardcoded units ← **in progress**
2. Database schema and importer for one faction. Source: Wahapedia's 11th
   edition CSV export (BSData was taken down in November 2026).
   - [x] `fetch.py`: download the export, skip if `Last_update.csv` is unchanged
   - [x] `parse.py`: rows → clean dataclasses, all factions
   - [x] SQLAlchemy schema + `load.py`, building a fresh SQLite file
   - [x] Periodic refresh inside the API, swapping in the new file
   - [ ] Parse wargear options (free-text HTML), so pickers only offer legal loadouts
3. API endpoints: list units, list wargear, run a simulation
   - [x] `GET /api/factions`, `GET /api/units`, `GET /api/units/{id}`
   - [x] `POST /api/simulate`: chosen weapons (with a models-firing count)
         against a defender's model profile, using dice averages
4. React UI: attacker/wargear picker, target picker, results
   - [x] Header, sidebar with attacker and defender pickers (faction + search),
         unit cards with stats, weapon selection, target profile, results table
   - [x] Show which weapon abilities apply, and toggles for half range,
         stationary and charged
5. Deploy to AWS with CI/CD
   - [x] Terraform: state bucket, budget alert, data and web buckets,
         API and refresh Lambdas, CloudFront, DNS, GitHub deploy role
   - [x] GitHub Actions: tests on every PR, deploy on push to `main`
   - [ ] Run Terraform from CI too (needs a more powerful role)
6. Extras: distribution charts, loadout comparison, points efficiency

### Engine feature layers (step 1)

- [x] Basic hit → wound → save → damage chain, strength-vs-toughness table
      (written for 10th; confirm against 11th)
- [x] AP and invulnerable saves
- [x] Torrent weapons hit automatically
- [x] Cover: worsens ranged BS by 1, as a toggle on the defender (11th, 13.08);
      always on for Stealth units
- [x] `DiceExpr` type for values like D6 and D3+1 (parse, average, roll)
- [x] Dice values feed the engine as averages (exact for expected damage)
- [ ] Re-rolls (only Twin-linked's wound re-roll so far)
- [x] Weapon abilities (`engine/abilities.py`): Sustained Hits, Lethal Hits,
      Devastating Wounds, Anti, Twin-linked, Rapid Fire, Blast, Cleave, Melta,
      Heavy, Lance, Psychic; not Precision, Hazardous, Indirect Fire
- [ ] Feel No Pain
- [x] Unit level: multiple weapons, models killed, overkill (`engine/allocation.py`:
      exact distribution, rank and file first, no spill-over; check against
      11th edition allocation in groups)
- [ ] Monte Carlo simulation, checked against the analytical engine

## Target folder structure

Grow into this as each stage starts. Don't create empty folders up front.

```
w40k-sim/
├── .github/workflows/      # backend.yml, frontend.yml, deploy.yml
├── backend/
│   ├── pyproject.toml
│   ├── src/w40k/
│   │   ├── engine/         # dice, models, expected, simulate, modifiers
│   │   ├── api/            # FastAPI app, routers, schemas
│   │   ├── db/             # SQLAlchemy models, database file switching
│   │   ├── data/           # fetch, parse, load, refresh
│   │   ├── services/       # DB rows -> engine -> response
│   │   └── config.py
│   ├── data/               # git-ignored: downloaded CSVs + built SQLite files
│   └── tests/              # engine/ holds most of the tests
├── frontend/               # React + Vite
├── infra/terraform/        # modules + per-env tfvars
├── docs/                   # this plan, rules assumptions, ADRs
└── docker-compose.yml      # later: local API container
```

## Working habits

- Small commits with clear messages
- A branch per feature (`git switch -c feature/damage-engine`), PRs into `main`
- Branch protection and a GitHub Actions test workflow once CI is set up

## Running the tests

```powershell
cd backend
uv sync
uv run pytest
```
