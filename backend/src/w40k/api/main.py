from fastapi import FastAPI

from w40k.api.routers import damage

app = FastAPI(title="w40k-sim")
app.include_router(damage.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
