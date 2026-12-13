# Image for the FastAPI app, used for both development and production.
# Dev-only settings (code mounts, --reload) live in docker-compose.dev.yml.

# slim = Debian with the minimum packages: smaller and faster to pull than the full image.
FROM python:3.12-slim

# All following paths are relative to /app inside the container.
WORKDIR /app

# Non-root user. UID/GID match your host user (passed from docker-compose.dev.yml),
# so files it creates in mounted folders are owned by you, not root.
ARG UID=1000
ARG GID=1000
RUN groupadd --gid ${GID} appuser \
    && useradd --uid ${UID} --gid ${GID} --create-home appuser \
    && chown appuser:appuser /app

# Don't write .pyc files (they'd also show up in the bind-mounted ./app on the host).
ENV PYTHONDONTWRITEBYTECODE=1
# Unbuffered stdout/stderr: logs appear in `docker compose logs` immediately.
ENV PYTHONUNBUFFERED=1

# Copy ONLY requirements first, then install. Docker caches each layer, so
# dependencies are reinstalled only when requirements.txt changes, not on
# every code change.
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the source, owned by appuser. .dockerignore keeps .env,
# .venv and .git out of the image.
COPY --chown=appuser:appuser . .

# Everything from here on (including the running app) runs as appuser.
# Packages above were installed as root, so appuser can't modify them.
USER appuser

# Documents the port the app listens on (the actual publishing is `ports:` in compose).
EXPOSE 8000

# --host 0.0.0.0: listen on all interfaces so traffic from outside the container
#   reaches it (127.0.0.1 would only accept connections from inside the container).
# No --reload here (production default); docker-compose.dev.yml adds it.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
