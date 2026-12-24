"""Serverless import and public route checks for the Vercel Flask entrypoint."""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

from airbnb_ops.db_path import (
    LOCAL_DATABASE_PATH,
    VERCEL_DATABASE_PATH,
    default_database_path,
)
from vercel_path import RestorePublicPath

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_default_database_path_prefers_configured_env(monkeypatch, tmp_path):
    configured = tmp_path / "ledger.sqlite3"
    monkeypatch.setenv("TIMEOE_AIRBNB_DB", str(configured))
    monkeypatch.setenv("AIRBNB_DB_PATH", str(tmp_path / "other.sqlite3"))
    monkeypatch.setenv("VERCEL", "1")
    assert default_database_path() == str(configured)


def test_default_database_path_uses_tmp_on_vercel(monkeypatch):
    monkeypatch.delenv("TIMEOE_AIRBNB_DB", raising=False)
    monkeypatch.delenv("AIRBNB_DB_PATH", raising=False)
    monkeypatch.setenv("VERCEL", "1")
    assert default_database_path() == VERCEL_DATABASE_PATH


def test_default_database_path_uses_local_data_dir(monkeypatch):
    monkeypatch.delenv("TIMEOE_AIRBNB_DB", raising=False)
    monkeypatch.delenv("AIRBNB_DB_PATH", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    assert default_database_path() == LOCAL_DATABASE_PATH


def test_serverless_handler_serves_homepage_and_health_without_secrets(monkeypatch):
    for name in (
        "SUPABASE_URL",
        "SUPABASE_PUBLISHABLE_KEY",
        "SUPABASE_SECRET_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_ANON_KEY",
        "GITHUB_WEBHOOK_SECRET",
        "TIMEOE_WORKER_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)

    from api.index import app

    client = app.test_client()
    home = client.get("/")
    health = client.get("/health")

    assert home.status_code == 200
    assert b"Temporal intelligence for operations." in home.data
    assert health.status_code == 200
    assert health.get_json() == {"status": "ok"}


def _copy_app(destination: Path) -> None:
    ignore = shutil.ignore_patterns(
        ".git",
        ".pytest_cache",
        "__pycache__",
        "data",
        "*.sqlite3",
    )
    shutil.copytree(REPO_ROOT, destination, ignore=ignore)


def _make_readonly(path: Path) -> None:
    for current, directories, files in os.walk(path):
        for name in files:
            file_path = Path(current) / name
            file_path.chmod(file_path.stat().st_mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)
        for name in directories:
            directory = Path(current) / name
            directory.chmod(directory.stat().st_mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)
    path.chmod(path.stat().st_mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)


def _restore_writable(path: Path) -> None:
    for current, directories, files in os.walk(path):
        Path(current).chmod(0o755)
        for name in directories:
            (Path(current) / name).chmod(0o755)
        for name in files:
            (Path(current) / name).chmod(0o644)


def test_serverless_import_succeeds_on_readonly_vercel_filesystem(tmp_path):
    app_dir = tmp_path / "var_task"
    _copy_app(app_dir)
    _make_readonly(app_dir)

    env = os.environ.copy()
    env["VERCEL"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(app_dir)
    for name in (
        "SUPABASE_URL",
        "SUPABASE_PUBLISHABLE_KEY",
        "SUPABASE_SECRET_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "AIRBNB_DB_PATH",
        "TIMEOE_AIRBNB_DB",
    ):
        env.pop(name, None)

    script = """
from api.index import app
client = app.test_client()
home = client.get("/")
health = client.get("/health")
command_center = client.get("/airbnb/command-center")
assert home.status_code == 200, home.status_code
assert health.status_code == 200, health.status_code
assert health.get_json() == {"status": "ok"}
assert command_center.status_code == 200, command_center.status_code
print("ok")
"""
    try:
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=app_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        _restore_writable(app_dir)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok" in result.stdout
    assert not (app_dir / "data").exists()


def test_vercel_config_does_not_rewrite_public_paths_to_function_file():
    config = json.loads((REPO_ROOT / "vercel.json").read_text())
    destinations = [
        rule.get("destination")
        for rule in config.get("rewrites", [])
        if isinstance(rule, dict)
    ]
    assert "/api/index.py" not in destinations
    assert "/api/index" not in destinations


def test_restore_public_path_recovers_health_from_raw_uri():
    captured = {}

    def inner(environ, start_response):
        captured["path"] = environ.get("PATH_INFO")
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [b"ok"]

    wrapped = RestorePublicPath(inner)
    wrapped(
        {"PATH_INFO": "/api/index.py", "RAW_URI": "/health?probe=1"},
        lambda status, headers: None,
    )
    assert captured["path"] == "/health"


def test_rewritten_function_path_still_serves_homepage_and_health():
    from api.index import app

    client = app.test_client()
    home = client.get("/", environ_overrides={"PATH_INFO": "/api/index.py", "RAW_URI": "/"})
    health = client.get(
        "/health",
        environ_overrides={"PATH_INFO": "/api/index.py", "RAW_URI": "/health"},
    )

    assert home.status_code == 200
    assert b"Temporal intelligence for operations." in home.data
    assert health.status_code == 200
    assert health.get_json() == {"status": "ok"}

