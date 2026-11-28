# w40k-sim

A Warhammer 40k damage calculator: FastAPI backend, React frontend. See
[docs/plan.md](docs/plan.md) for the roadmap.

## Running locally

You need [uv](https://docs.astral.sh/uv/) and Node.js. Run the backend and
frontend in two terminals.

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

## Tests

```powershell
cd backend
uv run pytest
```
