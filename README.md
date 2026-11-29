# w40k-sim

A Warhammer 40k damage calculator: FastAPI backend, React frontend. See
[docs/plan.md](docs/plan.md) for the roadmap.

## Running locally

You need [uv](https://docs.astral.sh/uv/) and Node.js.

**Quick start (Windows):** double-click `run.bat`, or run `.\run.bat` from a
terminal. It installs packages, starts the backend and frontend in their own
windows, and opens http://localhost:5173. Close those two windows to stop the
app. Add `--no-browser` to skip opening the browser.

**Or by hand**, in two terminals:

**Backend** (http://localhost:8000, interactive API docs at `/docs`):

```powershell
cd backend
uv sync
uv run uvicorn w40k.api.main:app --reload
```

**Frontend** (http://localhost:5173):

```powershell
cd frontend
npm install
npm run dev
```

The Vite dev server forwards `/api/*` requests to the backend, so start the
backend first.

## Unit data

Unit data comes from [Wahapedia's data export](https://wahapedia.ru/wh40k11ed/the-rules/data-export)
(powered by Wahapedia). It is downloaded into `backend/data/` and never
committed.

**You don't need to do anything.** When the API starts, it downloads the
export and builds a SQLite database in the background, which takes a few
seconds on the first run. Until then, unit endpoints return 503 and
`/api/health` reports `"loading"`. After that, it checks for updates every 24
hours and switches to a new database when the export changes.

To refresh by hand, for example with the API stopped:

```powershell
cd backend
uv run python -m w40k.data.refresh          # download and rebuild if changed
uv run python -m w40k.data.refresh --force  # rebuild regardless
```

Settings (environment variables):

| Variable | Default | Meaning |
|---|---|---|
| `W40K_DATA_DIR` | `backend/data` | Where CSVs and database files are kept |
| `W40K_REFRESH_HOURS` | `24` | How often to check for a new export |
| `W40K_REFRESH_ENABLED` | `true` | Set to `false` to never download |

## Tests

```powershell
cd backend
uv run pytest
```

The tests use invented fixture data in `backend/tests/fixtures/`, so they
never touch the network.
