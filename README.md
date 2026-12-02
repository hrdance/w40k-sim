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
| `W40K_DB_S3_URI` | unset | `s3://bucket/prefix` to share the built database through S3 (used on AWS) |

## Deployment

The app runs at https://w40k.harry.dance, in AWS account eu-west-2:

- **CloudFront** serves the frontend from a private S3 bucket and sends
  `/api/*` to the API Lambda.
- **`w40k-sim-api`** (Lambda) runs the FastAPI app. On a cold start it
  downloads the unit database from S3.
- **`w40k-sim-refresh`** (Lambda) runs daily. It rebuilds the database if the
  Wahapedia export changed and uploads it to S3.

**Code** deploys automatically: every push to `main` runs the tests, then
`.github/workflows/deploy.yml` updates the refresh Lambda and runs it once,
then updates the API Lambda and uploads the frontend. Running the refresh
first means the database in S3 matches the new code before the API reads it:
it rebuilds when the export has changed, or when the code's `SCHEMA_VERSION`
(in `backend/src/w40k/db/models.py`) differs from the one the database was
built with. Bump `SCHEMA_VERSION` whenever you change the tables.
It signs in to AWS with GitHub's OIDC token, so no AWS keys are stored.

**Infrastructure** changes are applied by hand from
`infra/terraform/envs/prod` (`terraform plan`, then `terraform apply`). Build
the Lambda zip first: `cd backend; uv run python scripts/build_lambda.py`.
`infra/terraform/bootstrap` (the state bucket and budget alert) keeps its
state locally and is applied only once.

To rebuild the unit database now rather than waiting for the schedule:

```powershell
aws lambda invoke --function-name w40k-sim-refresh --payload '{\"force\": true}' --cli-binary-format raw-in-base64-out out.json
```

## Tests

```powershell
cd backend
uv run pytest
```

The tests use invented fixture data in `backend/tests/fixtures/`, so they
never touch the network.
