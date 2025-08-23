#!/usr/bin/env bash
set -euo pipefail
REPO="/home/gaoda/quant_project"; cd "$REPO"
mkdir -p src/quant_project

cat > src/quant_project/__init__.py <<'EOF'
__all__ = ["__version__"]
__version__ = "0.1.0"
EOF

cat > src/quant_project/config.py <<'EOF'
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    ch_host: str = Field("localhost", alias="CH_HOST")
    ch_port: int = Field(9000, alias="CH_PORT")
    ch_user: str = Field("default", alias="CH_USER")
    ch_password: str | None = Field(None, alias="CH_PASSWORD")
    ch_database: str = Field("market_data", alias="CH_DATABASE")
    ch_secure: bool = Field(False, alias="CH_SECURE")

    http_timeout_seconds: float = Field(30.0, alias="HTTP_TIMEOUT_SECONDS")
    http_max_retries: int = Field(5, alias="HTTP_MAX_RETRIES")
    http_backoff_seconds: float = Field(1.2, alias="HTTP_BACKOFF_SECONDS")

    class Config:
        env_file = ".env"
        case_sensitive = False

settings = Settings()
EOF

cat > src/quant_project/db.py <<'EOF'
from __future__ import annotations
import time
from typing import Iterable
import clickhouse_connect
from .config import settings

class CH:
    def __init__(self):
        self.client = clickhouse_connect.get_client(
            host=settings.ch_host,
            port=settings.ch_port,
            username=settings.ch_user,
            password=settings.ch_password or "",
            secure=settings.ch_secure,
            database=settings.ch_database,
            connect_timeout=10,
        )

    def query(self, sql: str, params: dict | None = None):
        return self.client.query(sql, parameters=params or {})

    def execute(self, sql: str, params: dict | None = None):
        return self.client.command(sql, parameters=params or {})

    def insert_rows(self, table: str, columns: list[str], rows: Iterable[tuple]):
        self.client.insert(table=table, data=rows, column_names=columns)

    def wait_mutations(self, tables: list[str] | None = None, timeout_sec: int = 600):
        start = time.time()
        while True:
            q = self.client.query(
                """
                SELECT sum(not is_done) AS pending
                FROM system.mutations
                WHERE database = %(db)s AND is_done = 0
                """,
                parameters={"db": settings.ch_database},
            )
            pending = q.result_rows[0][0] if q.result_rows else 0
            if pending == 0:
                return
            if time.time() - start > timeout_sec:
                raise TimeoutError("Mutations did not finish in time")
            time.sleep(1)
EOF

cat > src/quant_project/cli.py <<'EOF'
from __future__ import annotations
import asyncio
from datetime import datetime, timezone
import typer
from rich import print

from .db import CH
from .etl.ingest_binance_dump import run_backfill
from .etl.ingest_binance_rest import sync_rest

app = typer.Typer(add_completion=False)

@app.command()
def ddl(path: str = "sql/ddl_clickhouse.sql"):
    ch = CH()
    with open(path, "r", encoding="utf-8") as f:
        sql = f.read()
    for stmt in [s.strip() for s in sql.split(";\n") if s.strip()]:
        ch.execute(stmt)
    print("[green]DDL applied.[/green]")

@app.command()
def backfill_spot(symbols: str, start: str, end: str):
    sdt = datetime.strptime(start + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    edt = datetime.strptime(end + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    asyncio.run(run_backfill(True, symbols.split(","), sdt, edt))

@app.command()
def backfill_futures_um(symbols: str, start: str, end: str):
    sdt = datetime.strptime(start + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    edt = datetime.strptime(end + "-01", "%Y-%m-%d").replace(tzinfo=timezone.utc)
    asyncio.run(run_backfill(False, symbols.split(","), sdt, edt))

@app.command()
def sync_spot_rest(symbols: str, days: int = 7):
    sync_rest(True, symbols.split(","), days)

@app.command()
def sync_futures_um_rest(symbols: str, days: int = 7):
    sync_rest(False, symbols.split(","), days)

if __name__ == "__main__":
    app()
EOF

echo "Core python files written."
