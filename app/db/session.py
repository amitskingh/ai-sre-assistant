"""
Database connection layer.

Three pieces, with very different lifetimes:
    engine        one per process      owns the connection pool
    SessionLocal  one per process      factory that builds Session objects
    Session (db)  one per HTTP request unit of work + transaction

Rule: share the engine, never share a Session across requests or threads.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

# The engine is NOT a connection: it manages a pool of connections (5 by default)
# and lends them out. It's created at module level so the whole process shares
# one pool (a module's code runs only once, on first import).
#
# It's lazy: no connection is made until the first query.
#
# URL format: postgresql+psycopg://user:pass@db:5432/ai_sre
#   postgresql -> SQL dialect     psycopg -> driver (psycopg 3)
#   db         -> Docker Compose service name (resolved by Docker DNS, not localhost)
#
# pool_pre_ping=True: check each pooled connection before handing it out and
# replace dead ones (e.g. after a Postgres restart). Costs one round trip; it
# avoids "server closed the connection unexpectedly" errors.
engine = create_engine(get_settings().database_url, pool_pre_ping=True)

# sessionmaker builds a factory: SessionLocal() -> a new, pre-configured Session.
#
# autoflush=False: don't send pending INSERT/UPDATEs automatically before every
#   query. Writes reach the DB only on explicit db.flush() / db.commit().
#
# expire_on_commit=False: keep object attributes loaded after commit(), so an
#   endpoint can `db.commit(); return obj` without a hidden re-SELECT or a
#   DetachedInstanceError. Tradeoff: the object may be slightly stale if another
#   process changes the row (fine for short, request-scoped sessions).
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency: one Session per request, always cleaned up.

    Usage:  def endpoint(db: Session = Depends(get_db)): ...

    Lifecycle (FastAPI drives the generator):
        1. before `yield`  -> create the session (setup)
        2. `yield db`      -> the endpoint runs with it
        3. `finally`       -> runs after the response, EVEN IF the endpoint raised

    Deliberately no commit() here: each endpoint decides its own transaction
    boundary and calls db.commit() itself. Read-only endpoints never commit.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        # Returns the connection to the pool (doesn't disconnect) and rolls back
        # any uncommitted transaction. Skipping this would leak connections until
        # the pool is exhausted and every request hangs.
        db.close()
