"""
Log model: one row per application log event.

Written by the ingestion API, counted by incident detection, and cited by ID
as evidence during investigations.
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    Enum,
    Identity,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LogLevel(StrEnum):
    """Allowed log levels. StrEnum members are plain strings ("ERROR")."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Log(Base):
    __tablename__ = "logs"

    # Auto-incrementing 64-bit ID. Short IDs are easy for the agent to cite.
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)

    # Service name as plain text (e.g. "payments"), lowercased on ingest.
    service: Mapped[str] = mapped_column(String(100), nullable=False)

    # Stored as VARCHAR(10) with a CHECK constraint (ck_logs_log_level)
    # that only allows the LogLevel values. No Postgres ENUM type.
    level: Mapped[LogLevel] = mapped_column(
        Enum(
            LogLevel,
            native_enum=False,
            create_constraint=True,
            name="log_level",
            length=10,
        ),
        nullable=False,
    )

    # When the event happened. TIMESTAMPTZ, stored in UTC.
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )

    # The log text. TEXT has no length limit (stack traces can be long).
    message: Mapped[str] = mapped_column(Text, nullable=False)

    # Extra fields that differ per service (trace_id, exception_type, ...).
    # Defaults to {} both in Python and in the database.
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )

    # sha256 of the log content. Unique, so the same log sent twice is skipped.
    dedup_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)

    # When we received the log. Set by the database clock.
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        # For "logs of service X between time A and B". Named explicitly
        # because the naming convention would only use the first column.
        Index("ix_logs_service_timestamp", "service", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<Log id={self.id} {self.service} {self.level} {self.timestamp}>"
