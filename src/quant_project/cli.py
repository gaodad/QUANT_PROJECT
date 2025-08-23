from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from typing import List, Optional

import typer
from rich import print

from .db import CH
from .etl.ingest_binance_dump import run_backfill
from .etl.ingest_binance_rest import sync_rest

app = typer.Typer(add_completion=False)


# ---------- helpers ----------

def _parse_month_like(s: str) -> datetime:
    """
    Accept 'YYYY-MM' or 'YYYY-MM-DD'. Normalize to the first day 00:00:00 UTC.
    """
    s = s.strip()
    if re.fullmatch(r"\d{4}-\d{2}$", s):
        dt = datetime.strptime(s, "%Y-%m").replace(day=1)
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}$", s):
        dt = datetime.strptime(s, "%Y-%m-%d")
        dt = dt.replace(day=1)  # 月粒度回填，用当月1号
    else:
        raise typer.BadParameter(f"Invalid date: {s}. Use YYYY-MM or YYYY-MM-DD.")
    return dt.replace(tzinfo=timezone.utc)


def _normalize_symbols(symbols_opt: Optional[List[str]], symbols_arg: Optional[str]) -> List[str]:
    """
    - 优先使用 --symbols/-s 选项（可多次或逗号/空格分隔）；
    - 兼容位置参数 SYMBOLS（可逗号/空格分隔）；
    - 去重、去空、转大写。
    """
    raw: List[str] = []
    if symbols_opt:
        for item in symbols_opt:
            raw += [x for x in re.split(r"[,\s]+", item.strip()) if x]
    elif symbols_arg:
        raw = [x for x in re.split(r"[,\s]+", symbols_arg.strip()) if x]
    else:
        raise typer.BadParameter("No symbols provided. Use --symbols or positional SYMBOLS.")

    out, seen = [], set()
    for s in raw:
        u = s.upper()
        if u and u not in seen:
            out.append(u)
            seen.add(u)
    return out


def _resolve_range(
    start_opt: Optional[str], end_opt: Optional[str],
    start_arg: Optional[str], end_arg: Optional[str],
):
    s = (start_opt or start_arg)
    e = (end_opt or end_arg)
    if not s or not e:
        raise typer.BadParameter("Missing start/end. Use --start/--end or positional START END.")
    return _parse_month_like(s), _parse_month_like(e)


# ---------- commands ----------

@app.command(name="ddl")
def ddl(path: str = "sql/ddl_clickhouse.sql"):
    ch = CH()
    with open(path, "r", encoding="utf-8") as f:
        sql = f.read()
    for stmt in [s.strip() for s in sql.split(";\n") if s.strip()]:
        ch.execute(stmt)
    print("[green]DDL applied.[/green]")


@app.command(name="backfill-spot")
def backfill_spot(
    # 兼容老脚本的三段“位置参数”写法：SYMBOLS START END
    symbols_arg: Optional[str] = typer.Argument(None, help="(Positional) symbols, comma/space separated."),
    start_arg: Optional[str]   = typer.Argument(None, help="(Positional) start month: YYYY-MM or YYYY-MM-DD"),
    end_arg: Optional[str]     = typer.Argument(None, help="(Positional) end month: YYYY-MM or YYYY-MM-DD"),
    # 新推荐：选项写法
    symbols: Optional[List[str]] = typer.Option(
        None, "--symbols", "-s",
        help="Symbols. Repeatable or comma/space separated, e.g. -s BTCUSDT -s ETHUSDT or -s 'BTCUSDT,ETHUSDT'",
        rich_help_panel="Symbols",
    ),
    start: Optional[str] = typer.Option(None, "--start", help="Start month: YYYY-MM or YYYY-MM-DD"),
    end:   Optional[str] = typer.Option(None, "--end",   help="End month: YYYY-MM or YYYY-MM-DD"),
):
    syms = _normalize_symbols(symbols, symbols_arg)
    sdt, edt = _resolve_range(start, end, start_arg, end_arg)
    asyncio.run(run_backfill(True, syms, sdt, edt))


@app.command(name="backfill-futures-um")
def backfill_futures_um(
    symbols_arg: Optional[str] = typer.Argument(None, help="(Positional) symbols, comma/space separated."),
    start_arg: Optional[str]   = typer.Argument(None, help="(Positional) start month: YYYY-MM or YYYY-MM-DD"),
    end_arg: Optional[str]     = typer.Argument(None, help="(Positional) end month: YYYY-MM or YYYY-MM-DD"),
    symbols: Optional[List[str]] = typer.Option(
        None, "--symbols", "-s",
        help="Symbols. Repeatable or comma/space separated.",
        rich_help_panel="Symbols",
    ),
    start: Optional[str] = typer.Option(None, "--start", help="Start month: YYYY-MM or YYYY-MM-DD"),
    end:   Optional[str] = typer.Option(None, "--end",   help="End month: YYYY-MM or YYYY-MM-DD"),
):
    syms = _normalize_symbols(symbols, symbols_arg)
    sdt, edt = _resolve_range(start, end, start_arg, end_arg)
    asyncio.run(run_backfill(False, syms, sdt, edt))


@app.command(name="sync-spot-rest")
def sync_spot_rest(
    symbols_arg: Optional[str] = typer.Argument(None, help="(Positional) symbols, comma/space separated."),
    symbols: Optional[List[str]] = typer.Option(
        None, "--symbols", "-s",
        help="Symbols. Repeatable or comma/space separated.",
        rich_help_panel="Symbols",
    ),
    days: int = typer.Option(7, "--days", "-d", help="Lookback days to sync"),
):
    syms = _normalize_symbols(symbols, symbols_arg)
    sync_rest(True, syms, days)


@app.command(name="sync-futures-um-rest")
def sync_futures_um_rest(
    symbols_arg: Optional[str] = typer.Argument(None, help="(Positional) symbols, comma/space separated."),
    symbols: Optional[List[str]] = typer.Option(
        None, "--symbols", "-s",
        help="Symbols. Repeatable or comma/space separated.",
        rich_help_panel="Symbols",
    ),
    days: int = typer.Option(7, "--days", "-d", help="Lookback days to sync"),
):
    syms = _normalize_symbols(symbols, symbols_arg)
    sync_rest(False, syms, days)


if __name__ == "__main__":
    app()