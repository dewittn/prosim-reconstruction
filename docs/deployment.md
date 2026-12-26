# PROSIM Deployment Guide

## Quick Start

### Docker (Recommended)

```bash
# Production
docker compose up -d

# Development (hot reload)
docker compose --profile dev up prosim-dev
```

The app will be available at `http://localhost:8000`.

### Local (No Docker)

```bash
# Create virtual environment
python3.11 -m venv .venv
source .venv/bin/activate

# Install with web dependencies
pip install -e ".[web]"

# Run
uvicorn web.app:app --host 127.0.0.1 --port 8000
```

## Environment Variables

All configuration is via environment variables. Defaults are suitable for development.

| Variable | Default | Description |
|----------|---------|-------------|
| `PROSIM_DATABASE_URL` | `sqlite:///./data/classes.db` | SQLAlchemy database URL |
| `PROSIM_DEBUG` | `false` | Enable debug mode (SQL logging, etc.) |

The address and port are options of `uvicorn` (`--host`, `--port`). In Docker, `PROSIM_PORT` picks the port on your computer.

## Docker Details

### Production (`Dockerfile`)

Multi-stage build using `python:3.11-slim`:

1. **Build stage** -- installs package + web dependencies into `/install` prefix
2. **Runtime stage** -- copies installed packages and app source, runs as non-root `prosim` user

Features:
- Non-root user for security
- Health check on `/health` endpoint
- `PYTHONUNBUFFERED=1` for proper log streaming
- `PYTHONDONTWRITEBYTECODE=1` to avoid `.pyc` clutter

### Development (`Dockerfile.dev`)

Single-stage build with editable install (`pip install -e ".[web,dev]"`).
Source directories are bind-mounted for hot reload via `uvicorn --reload`.

### Data Persistence

SQLite database is stored at `/app/data/classes.db` inside the container.
The `prosim_data` Docker volume is mounted at `/app/data` to persist data across container restarts.

```bash
# Back up the database
docker compose exec prosim cp /app/data/classes.db /app/data/classes.db.bak
docker compose cp prosim:/app/data/classes.db.bak ~/prosim-backup.db

# View volume location
docker volume inspect prosim_data
```

A backup holds every private link, so keep it outside the project folder and don't share it.

Versions before this one kept their games in `prosim.db` in the same folder. Those games are not carried over. The file is left where it is, never opened and never deleted.

### Finding a Lost Teacher Link

A class's teacher link is the only way back to its page. Whoever runs the server can look it up:

```bash
# Local, from the project folder
python -m web.links

# Docker
docker compose exec prosim python -m web.links

# Docker, only the classes with "monday" in the name
docker compose exec prosim python -m web.links monday
```

Each line shows the date the class was made, the link's path and the class name. Put the site's address in front of the path, and send it only to that teacher: anyone who has the link can open the class.

### Weeks That Run by Themselves

A teacher can have the week run at the due time. This needs no timer or background job: the first visit to any page of the class after that moment runs the week, as if it had run on time. Results still wait for the teacher to send them.

### Languages

Each file in `web/languages/` that ends in `.po` is a language the site offers next to English. With none there, the site has no choice of language. [CONTRIBUTING.md](../CONTRIBUTING.md#translations) explains how to add one. A file is read once, so restart the site after changing one. If a file can't be read, the site doesn't start and names it.

A choice on the front page is kept in a cookie named `language`. The language of a class or a plant is kept in `classes.db`.

### After an Update

A `classes.db` made by the version just before this one is brought up to date when the site starts, and every class is kept. The older version can't open the file after that, so make a backup first if you may want to go back.

If `classes.db` was made by any other version with different tables, the site doesn't start. It names the file and leaves it as it is. Move the file somewhere safe to start with a new one.

### Building and Running

```bash
# Build production image
docker compose build prosim

# Run in foreground (see logs)
docker compose up prosim

# Run in background
docker compose up -d prosim

# View logs
docker compose logs -f prosim

# Stop
docker compose down

# Stop and remove volumes (DELETES DATA)
docker compose down -v
```

### Custom Port

```bash
# Via environment variables
PROSIM_PORT=3000 docker compose up -d

# Or via .env file (create in project root)
echo 'PROSIM_PORT=3000' >> .env
docker compose up -d
```

## Who Can Reach It

Docker Compose makes the site available to everyone on the same network, so a teacher can run it on a laptop for a classroom. The address is plain `http`, which isn't encrypted: others on that network can read the private links as they are used, and open the plants and the class they belong to. On a network you don't trust, or on the internet, use `https` as described next.

## Reverse Proxy

For production, place PROSIM behind a reverse proxy (nginx, Caddy, Traefik) for TLS termination.

### Caddy (simplest)

```
prosim.example.com {
    reverse_proxy localhost:8000
}
```

### Nginx

```nginx
server {
    listen 443 ssl;
    server_name prosim.example.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

## Architecture Notes

- **FastAPI** serves the web interface with Jinja2 templates
- **The floor** is drawn in the browser by plain JavaScript modules. There is no build step and there are no image files. A browser without JavaScript gets the Classic pages
- **SQLite** stores classes, plants, plans and worker files in four tables. A plant's state and a plan's choices are JSON
- **Private links** are the only way in: there are no accounts. A link's key is stored as it is, so that it can be copied again. Anyone who can read the database file or the server's access log can read the links
- **Finished games are kept** and can still be opened, but not changed. The teacher's results file, `/t/<key>/results.csv`, has every student's name, so treat it like the class list
- **Nothing is loaded from other hosts.** Fonts, scripts and styles come from the site itself. The fonts' licence is in `web/static/fonts/OFL.txt`
- **No external services** required (no Redis, Postgres, etc.)
- **Single process** is sufficient -- SQLite handles concurrent reads well, and writes are small: a plan is saved as it is filled in, and a week is run in one step
- **Open to anyone:** the front page, `/class/new`, `/solo/new`, the rules at `/rules`, the practice week at `/week-1` and the pages under it, `/health`, `/language`, which keeps a visitor's choice, and `/languages/<code>.js`, the words for the scripts. The practice week stores nothing on the server. Everything else needs a private link. Addresses from versions before this one, such as `/help` and `/game/...`, lead to the front page
- The `/health` endpoint returns `{"status": "healthy"}` for monitoring
