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


def _qp_optimize(self, table: str, final: bool=False, partition: str|None=None):
    sql = f"OPTIMIZE TABLE {table}"
    if partition:
        # 注意：ClickHouse 这里 partition 通常是 'YYYYMM' 这样的字符串
        sql += f" PARTITION {partition!r}"
    if final:
        sql += " FINAL"
    # 不用 FINAL，除非手工维护场景
    self.execute(sql)

try:
    CH.optimize = _qp_optimize  # type: ignore[name-defined]
except NameError:
    pass
