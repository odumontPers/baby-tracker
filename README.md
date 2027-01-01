# baby-tracker

A phone web app for two people to log one baby's feeds (ml) and mood.

- **Enter:** add millilitres (and how many minutes the feed took, to add it to the mood timeline), or tap a mood. Tapping the running mood stops it.
- **Food:** the total since 00:00, each feed editable.
- **Moods:** a timeline since 00:00, editable, with CSV export for a date range.

> **There is no login.** Anyone who can reach the port can read and change everything.
> Run it on your home network or over a VPN. Never expose it to the internet.

## Set it up

On a machine that stays on, with Docker:

```bash
curl -fsSLO https://raw.githubusercontent.com/odumontPers/baby-tracker/main/docker-compose.yml
```

```bash
docker compose up -d
```

Open `http://<that machine's IP>:8080` on each phone, then **Add to Home Screen**.
To use it away from home, install [Tailscale](https://tailscale.com) on the machine and both phones
and open the machine's Tailscale address instead.

`BABY_PORT` changes the port; `TZ` (default `Europe/Brussels`) sets where midnight falls.

If the pull is refused, the image package is still private: make it public under
the package's settings on GitHub, or run `docker login ghcr.io` first.

### Update

```bash
docker compose pull && docker compose up -d
```

### Back up

The data is one SQLite file in the `baby-data` volume.

```bash
docker compose exec app python -c "import sqlite3; s=sqlite3.connect('/data/baby.db'); s.backup(sqlite3.connect('/data/backup.db'))"
```

```bash
docker compose cp app:/data/backup.db ./baby-backup.db
```

## Rules of the app

- Times are stored in UTC and shown in `TZ`; a day runs from local 00:00.
- Only mood start times are stored: a mood lasts until the next one, across midnight too.
- A second mood tap within the same minute replaces the first.
- Feeding (the mood) and millilitres are logged separately, but a feed can add a feeding mood for its duration.
- A time without a date means its latest past occurrence. Future times are refused.
- Phones refresh every 5 seconds. Nothing is queued offline: an unsaved entry says so.

## Develop

```bash
uv sync --dev && (cd web && npm ci && npm run build)
```

```bash
DATABASE_PATH=./data/baby.db WEB_DIR=./web/dist PYTHONPATH=src uv run uvicorn app.main:app_factory --factory
```

Checks, as CI runs them:

```bash
uv run ruff check src tests && uv run ruff format --check src tests && uv run mypy src && uv run pytest
```

```bash
cd web && npm run lint && npm run typecheck && npm test && npm run build
```

After an API change: `PYTHONPATH=src uv run python -m app.export_openapi && (cd web && npm run gen:api)`.

## Release

Bump `version` in `pyproject.toml` and `src/app/__init__.py` on `main`. `release.yml` tags it and
`docker-build-push.yml` publishes `ghcr.io/odumontpers/baby-tracker` (amd64 and arm64).
The repository secret `LLM_API_KEY` is optional: it enables the AI PR review and written release notes.
