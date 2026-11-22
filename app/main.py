"""
FastAPI application entrypoint.

The Dockerfile starts this with:  uvicorn app.main:app
    app.main -> this module (app/main.py)
    :app     -> the FastAPI instance below
"""

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

app = FastAPI(title="AI SRE Assistant")


# A plain `def` (not `async def`) because SQLAlchemy sync calls block.
# FastAPI runs `def` endpoints in a threadpool, so they don't block the event loop.
@app.get("/health")
def health(db: Session = Depends(get_db)):
    """
    Health check that verifies the whole path to the database:
    app -> Docker network -> Postgres -> credentials.

    "The process is running" isn't enough for an SRE tool; we check the
    dependency the app actually needs.
    """
    try:
        # text() marks raw SQL explicitly (required in SQLAlchemy 2.0).
        # SELECT 1 is the cheapest query that proves the connection works.
        db.execute(text("SELECT 1"))
    except Exception:
        # 503 Service Unavailable: load balancers and health checkers read the
        # status code, not the body. Don't leak exception details to clients.
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unreachable"},
        )
    return {"status": "ok", "database": "ok"}
