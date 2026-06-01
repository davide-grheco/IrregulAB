# Deployment Guide

## Environment variables

- Create a `./env` file (e.g., `.env`) outside version control and never commit your real credentials.
- Populate it with your MariaDB connection string, e.g.
  ```
  DATABASE_URL=mysql+pymysql://irregulab_user:strong_passphrase@db.example.com:3306/irregulab
  ```
- The application (`src/database/database.py:12-26`) will automatically use `DATABASE_URL` when present and fall back to
  `sqlite:///<DB_PATH>` (default `panels.db`) otherwise, keeping local testing on SQLite unchanged.
- Optionally set `DB_PATH=/app/panels.db` when you want the SQLite file on a predictable volume for local builds.

## Running with Docker Compose (production)

1. Run the default compose stack (`Dockerfile`) with `docker compose --env-file prod.env up --build`.
   - `prod.env` should contain `DATABASE_URL` so the container connects to MariaDB instead of SQLite.
   - The service also picks up `DB_PATH`/`PYTHONUNBUFFERED` as defined for the production configuration.
2. Keep production env files outside version control and share a `prod.env.example` if others need a template.

## Running Docker Compose for development

1. Start the dev stack with `docker compose -f docker-compose.yaml -f docker-compose.dev.yaml --env-file .env up --build`.
   - This merges the dev override over the production definition, enabling watchers, `Dockerfile.dev`, and live reload.
   - Provide `.env` with any local overrides (you can omit `DATABASE_URL` so SQLite is used locally).
2. The dev image runs `pip install -e .[dev]`, keeps the watcher rules, and launches `python manage.py runserver`.
3. Keep `.env` out of Git and share a `.env.example` for developers.

## Production considerations

- The production image runs `pip install .` and starts `gunicorn` via `irregulab_django.wsgi:application` (no auto-reload).
- Supply runtime credentials via env files or secrets:
  - Compose: `docker compose --env-file prod.env up --build` or configure `env_file`/`environment` so `DATABASE_URL` is injected without baking secrets into the image.
  - Other platforms: inject the connection string through your secret store/config maps before launching the container.
- Mount a volume for persistent storage if you still rely on SQLite for fallback data.

## Database initialization

1. Create the database and user in MariaDB:
   ```sql
   CREATE DATABASE irregulab CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   CREATE USER 'irregulab_user'@'%' IDENTIFIED BY 'strong_passphrase';
   GRANT ALL PRIVILEGES ON irregulab.* TO 'irregulab_user'@'%';
   FLUSH PRIVILEGES;
   ```
2. Point `DATABASE_URL` at this database (see Environment variables above).
3. The Django/Scrapy stack will create tables via SQLAlchemy on first run (`database/database.py` calls
   `Base.metadata.create_all`).

## Key reminders

- The image builds do not run the scraper; install the optional scraping dependencies (`pip install .[scraping]`), run
  `playwright install chrome`, and execute `python scripts/run_spiders.py` (all manufacturers) or
  `python scripts/run_spiders.py biorad` (one manufacturer) when you need fresh PDFs.
- Use `pip install -e .[dev]` in dev and `pip install .` in prod to keep dependency sets lean.
- For fast testing without MariaDB, unset `DATABASE_URL` so SQLite (`panels.db`) stays in use.
