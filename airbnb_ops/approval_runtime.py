"""Request-safe SQLite approval runtime."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .approval_store import ApprovalStore
from .db_path import default_database_path


class ApprovalRuntime:
    """Open short-lived SQLite connections instead of sharing one globally."""

    def __init__(self, database_path: str | Path | None = None) -> None:
        self.database_path = Path(database_path or default_database_path())
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def store(self) -> Iterator[ApprovalStore]:
        connection = sqlite3.connect(self.database_path)
        try:
            yield ApprovalStore(connection)
        finally:
            connection.close()
