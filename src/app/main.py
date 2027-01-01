"""FastAPI application factory. No authentication: keep it on a private network."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse

from app import __version__, service
from app.config import Settings
from app.db import connect
from app.migrations import apply_migrations, schema_version
from app.models import Day, Feed, FeedPatch, MoodAdded, MoodEntry, MoodPatch, NewFeed, NewMood

log = logging.getLogger("app")

ERRORS: dict[type[Exception], int] = {
    service.NotFound: 404,
    service.Conflict: 409,
    service.Invalid: 422,
}


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


def _error(status: int) -> object:
    def handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=status)

    return handler


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    tz = settings.tz

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        conn = connect(settings.database_path)
        try:
            log.info("schema version %s", apply_migrations(conn))
        finally:
            conn.close()
        yield

    app = FastAPI(title="baby-tracker", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    for exc, status in ERRORS.items():
        app.add_exception_handler(exc, _error(status))  # type: ignore[arg-type]

    @app.get("/healthz")
    def healthz(conn: sqlite3.Connection = Depends(get_conn)) -> dict[str, object]:
        return {"status": "ok", "schema_version": schema_version(conn), "version": __version__}

    @app.get("/api/day")
    def day(date: date | None = None, conn: sqlite3.Connection = Depends(get_conn)) -> Day:
        return service.read_day(conn, tz, date)

    @app.post("/api/feeds", status_code=201)
    def add_feed(body: NewFeed, conn: sqlite3.Connection = Depends(get_conn)) -> Feed:
        return service.add_feed(conn, tz, body.ml, body, body.minutes)

    @app.patch("/api/feeds/{feed_id}")
    def edit_feed(
        feed_id: int, body: FeedPatch, conn: sqlite3.Connection = Depends(get_conn)
    ) -> Feed:
        return service.edit_feed(conn, tz, feed_id, body.ml, body)

    @app.delete("/api/feeds/{feed_id}", status_code=204)
    def delete_feed(feed_id: int, conn: sqlite3.Connection = Depends(get_conn)) -> None:
        service.delete_feed(conn, feed_id)

    @app.post("/api/moods", status_code=201)
    def add_mood(body: NewMood, conn: sqlite3.Connection = Depends(get_conn)) -> MoodAdded:
        return service.add_mood(conn, tz, body.mood, body)

    @app.patch("/api/moods/{mood_id}")
    def edit_mood(
        mood_id: int, body: MoodPatch, conn: sqlite3.Connection = Depends(get_conn)
    ) -> MoodEntry:
        return service.edit_mood(conn, tz, mood_id, body.mood, body)

    @app.delete("/api/moods/{mood_id}", status_code=204)
    def delete_mood(mood_id: int, conn: sqlite3.Connection = Depends(get_conn)) -> None:
        service.delete_mood(conn, mood_id)

    @app.get("/api/export.csv", response_class=Response)
    def export(first: date, last: date, conn: sqlite3.Connection = Depends(get_conn)) -> Response:
        return Response(
            service.export_csv(conn, tz, first, last),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="baby-{first}-to-{last}.csv"'},
        )

    if settings.web_dir and settings.web_dir.is_dir():
        _mount_spa(app, settings.web_dir)

    return app


def _mount_spa(app: FastAPI, root: Path) -> None:
    index = root / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        candidate = (root / path).resolve()
        if path and candidate.is_file() and root.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index)


def app_factory() -> FastAPI:  # uvicorn --factory app.main:app_factory
    return create_app()
