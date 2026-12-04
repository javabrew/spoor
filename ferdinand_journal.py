"""Market-data helpers used across Spoor: a tastytrade/dxFeed session, quotes,
and daily closes.

Spoor grew up inside a larger trading project and imports these three helpers
as `ferdinand_journal.get_session / fetch_quotes / daily_closes`. This module
provides them standalone, under the same name, so the scripts run without the
parent project. If the parent project is on sys.path first, its copy is used.

Credentials are read from `secrets_local.py` in SECRETS_DIR (never committed;
see secrets_local.example.py).
"""
from __future__ import annotations

import asyncio
import inspect
import os
import re
import sys
from datetime import datetime, time, timezone

_HERE = os.path.dirname(os.path.abspath(__file__))
SECRETS_DIR = os.environ.get(
    "SECRETS_DIR", os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))


async def get_session():
    """Authenticated tastytrade session (OAuth client secret + refresh token)."""
    from tastytrade import Session
    for d in (SECRETS_DIR, _HERE):
        if d not in sys.path:
            sys.path.insert(0, d)
    from secrets_local import CLIENT_SECRET, REFRESH_TOKEN
    return Session(CLIENT_SECRET, refresh_token=REFRESH_TOKEN)


async def _maybe_await(x):
    return await x if inspect.isawaitable(x) else x


async def fetch_quotes(session, equities=(), options=(), chunk=20):
    """{symbol: market-data row}, requested in batches of `chunk` (the endpoint
    rejects long symbol lists). Symbols that are not plain tickers are skipped."""
    from tastytrade.market_data import get_market_data_by_type
    quotable = re.compile(r"^[A-Z][A-Z.]{0,5}$")
    eq = [s for s in equities if quotable.match(str(s).strip())]
    op = list(options)
    out = {}
    for i in range(0, max(len(eq), len(op), 1), chunk):
        part_eq, part_op = eq[i:i + chunk], op[i:i + chunk]
        if not part_eq and not part_op:
            continue
        try:
            rows = await _maybe_await(get_market_data_by_type(
                session, equities=part_eq, options=part_op))
        except Exception as e:
            print(f"QUOTE ERROR ({len(part_eq)} eq, {len(part_op)} opt): {type(e).__name__} {e}")
            continue
        for r in rows:
            out[str(r.symbol).strip()] = r
    return out


async def daily_closes(session, symbols, start, until=None, timeout=60, idle=4):
    """{symbol: {date: close}} from dxFeed daily candles since `start`.

    Returns once every symbol has a close for `until`, or once no candle has
    arrived for `idle` seconds, or after `timeout` seconds overall.
    """
    from tastytrade.streamer import DXLinkStreamer
    from tastytrade.dxfeed import Candle

    out = {sym: {} for sym in symbols}
    async with DXLinkStreamer(session) as streamer:
        await streamer.subscribe_candle(
            list(symbols), "1d",
            start_time=datetime.combine(start, time(), tzinfo=timezone.utc))

        async def collect():
            events = streamer.listen(Candle).__aiter__()
            received = False
            while True:
                try:
                    c = await asyncio.wait_for(events.__anext__(),
                                               timeout=idle if received else timeout)
                except (asyncio.TimeoutError, StopAsyncIteration):
                    return
                received = True
                sym = c.event_symbol.split("{")[0]
                if sym in out and c.close:
                    d = datetime.fromtimestamp(c.time / 1000, tz=timezone.utc).date()
                    out[sym][d] = float(c.close)
                if until is not None and all(until in v for v in out.values()):
                    return

        try:
            await asyncio.wait_for(collect(), timeout=timeout)
        except asyncio.TimeoutError:
            pass
    return out
