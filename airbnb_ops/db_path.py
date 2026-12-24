"""Default SQLite path for local runs and Vercel serverless functions."""

from __future__ import annotations

import os

LOCAL_DATABASE_PATH = "data/airbnb_ops.sqlite3"
VERCEL_DATABASE_PATH = "/tmp/airbnb_ops.sqlite3"


def default_database_path() -> str:
    """Return a writable SQLite path unless the operator configured one.

    Vercel function filesystems are read-only except for ``/tmp``. The local
    ``data/`` directory remains the default outside that runtime.
    """
    configured = os.getenv("TIMEOE_AIRBNB_DB") or os.getenv("AIRBNB_DB_PATH")
    if configured:
        return configured
    if os.getenv("VERCEL"):
        return VERCEL_DATABASE_PATH
    return LOCAL_DATABASE_PATH
