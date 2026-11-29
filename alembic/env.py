"""
Alembic migration environment.

Every alembic command (upgrade, downgrade, revision --autogenerate, current...)
runs this script. Its jobs:
    1. Point Alembic at the database: the URL comes from the app's settings,
       never from alembic.ini (which is committed to git).
    2. Give Alembic the models' metadata (target_metadata) so autogenerate can
       compare "what the models say" with "what the database has".
    3. Run the migrations, either online (against a live DB) or offline
       (print SQL only).
"""

# Import groups (sorted by Ruff's isort rules): standard library, then
# third-party, then our own `app` package. ruff.toml marks `alembic` as
# third-party; otherwise the local alembic/ folder would make Ruff think it's
# our own code.
#
# logging              ← Python standard library
#  └── config          ← submodule for setting up logging from config
#       ├── fileConfig()   ← reads settings from an INI file
#       └── dictConfig()   ← reads settings from a Python dict
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Our app's code: importable because alembic.ini sets `prepend_sys_path = .`
# and Alembic runs from /app inside the container.
# `import app.models` registers every model's table on Base.metadata. Linters
# see it as unused, but autogenerate depends on it, hence the noqa.
import app.models  # noqa: F401
from app.core.config import get_settings
from app.db.base import Base

# The Alembic Config object: gives access to the values in alembic.ini.
config = context.config

# Set the DB URL at runtime from the same source the app uses (DATABASE_URL).
# '%' is special in configparser (which backs alembic.ini), so escape it as
# '%%'. URL-encoded passwords (e.g. "p%40ss") would otherwise crash here.
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))

# Configure Python logging from the [loggers]/[handlers] sections of alembic.ini
# (this is what prints the "INFO [alembic.runtime.migration] ..." lines).
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# The schema autogenerate compares against the live database.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Offline mode: `alembic upgrade head --sql`.

    Doesn't connect to the database; it just renders the migration SQL to
    stdout. Useful for reviewing the exact DDL, or handing it to a DBA.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,  # inline parameter values into the printed SQL
        dialect_opts={"paramstyle": "named"},
        compare_type=True,  # also detect column TYPE changes (e.g. String(100) -> String(255))
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Online mode (the normal case): connect to the database and apply migrations.
    """
    # A dedicated engine just for this migration run.
    # NullPool: open one connection, close it when done. No pool is needed for a
    # short-lived CLI command (unlike the app's long-lived engine in session.py).
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",  # read the "sqlalchemy.url" key set above
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,  # also detect column TYPE changes
        )

        # Postgres supports transactional DDL: if any statement in a migration
        # fails, the whole migration rolls back instead of leaving a half-applied
        # schema.
        with context.begin_transaction():
            context.run_migrations()


# Alembic decides the mode from the command line (`--sql` means offline).
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
