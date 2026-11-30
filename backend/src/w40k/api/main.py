import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request

from w40k.api.routers import damage, units
from w40k.config import Settings
from w40k.data import remote
from w40k.data.refresh import refresh_loop
from w40k.db.session import Database

log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    db = Database(settings.db_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.db_s3_uri:
            # On AWS a separate job builds the database; fetch its latest copy.
            # Done before serving, as there's nothing on this disk yet.
            try:
                await asyncio.to_thread(remote.pull, settings, db)
            except Exception:
                log.exception("Couldn't download the unit database")
        else:
            # Serve the last database straight away (if any), then refresh in
            # the background so startup isn't blocked by the download.
            db.open_latest()
        task = asyncio.create_task(refresh_loop(settings, db)) if settings.refresh_enabled else None
        yield
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        db.close()

    app = FastAPI(title="w40k-sim", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = db
    app.include_router(damage.router)
    app.include_router(units.router)

    @app.get("/api/health")
    def health(request: Request) -> dict:
        info = request.app.state.db.info()
        data = None if info is None else {
            "source_stamp": info.source_stamp,
            "imported_at": info.imported_at.isoformat(),
            "unit_count": info.unit_count,
        }
        return {"status": "ok" if info else "loading", "data": data}

    return app


logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s - %(message)s")
app = create_app()
