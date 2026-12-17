"""S&P 500 constituent weights, from State Street's daily SPY holdings file.

The market-cap prior in ``app.optimization.portfolio`` needs the index's
constituent weights. State Street publishes SPY's holdings as a free XLSX (no key,
no signup); SPY's weights are a close proxy for the official S&P 500 index weights.
This router downloads that file, parses it, and snapshots the result into the
``MarketWeight`` table, refreshing only when the file's "as of" date is newer. If
ingestion fails, it serves the most recent snapshot instead of erroring.
"""

import io
import logging
from datetime import date, datetime

import httpx
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.database.market import market_proxy, market_weight

logger = logging.getLogger(__name__)
router = APIRouter()

SPY_HOLDINGS_URL = (
    "https://www.ssga.com/library-content/products/fund-data/"
    "etfs/us/holdings-daily-us-en-spy.xlsx"
)
PROXY_NAME = "SPY"

_AS_OF_PREFIX = "As of "


def _extract_as_of_date(raw: pd.DataFrame) -> date:
    for _, row in raw.iterrows():
        label = str(row.iloc[0]) if pd.notna(row.iloc[0]) else ""
        if label.strip() == "Holdings:":
            value = str(row.iloc[1])
            if value.startswith(_AS_OF_PREFIX):
                return datetime.strptime(value[len(_AS_OF_PREFIX):], "%d-%b-%Y").date()
    raise ValueError("Could not locate the holdings 'as of' date in the SPY file.")


def _parse_spy_holdings(content: bytes) -> tuple[dict[str, float], date]:
    raw = pd.read_excel(io.BytesIO(content), header=None, dtype=object)

    header_row = next(
        i for i, row in raw.iterrows() if {"Ticker", "Weight"} <= set(row)
    )
    as_of = _extract_as_of_date(raw)

    tickers = raw.iloc[header_row + 1:, 1].astype(str)
    weights = pd.to_numeric(raw.iloc[header_row + 1:, 4], errors="coerce")
    ok = tickers.str.fullmatch(r"[A-Z]+(?:\.[A-Z])?") & weights.notna()

    tickers = tickers[ok]
    weights = weights[ok].astype(float)
    if not 495 <= len(tickers) <= 510:
        raise ValueError(f"Unexpected SPY holdings count: {len(tickers)}")

    normalized = weights / weights.sum()
    return {t: float(w) for t, w in zip(tickers, normalized)}, as_of


async def _download_holdings(url: str) -> bytes:
    async with httpx.AsyncClient() as client:
        response = await client.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"},
            timeout=30.0,
        )
        response.raise_for_status()
        return response.content


async def _proxy_id(session: AsyncSession) -> int | None:
    result = await session.execute(
        select(market_proxy.c.Id).where(market_proxy.c.ProxyName == PROXY_NAME)
    )
    return result.scalar()


async def _load_snapshot(session: AsyncSession) -> dict[str, float]:
    proxy_id = await _proxy_id(session)
    if proxy_id is None:
        raise HTTPException(502, "SPY holdings ingestion failed and no snapshot exists.")

    rows = await session.execute(
        select(market_weight.c.Ticker, market_weight.c.Weight).where(
            market_weight.c.ProxyId == proxy_id
        )
    )
    weights = {ticker: weight for ticker, weight in rows.all()}
    if not weights:
        raise HTTPException(502, "SPY holdings ingestion failed and no snapshot exists.")
    return weights


@router.get("/weights/spy")
async def get_spy_weights(session: AsyncSession = Depends(get_session)) -> dict[str, float]:
    try:
        content = await _download_holdings(SPY_HOLDINGS_URL)
        weights, as_of = _parse_spy_holdings(content)
    except (httpx.HTTPError, ValueError):
        logger.exception("SPY holdings ingestion failed; serving the last snapshot.")
        return await _load_snapshot(session)

    proxy_id = await _proxy_id(session)
    if proxy_id is None:
        result = await session.execute(
            insert(market_proxy)
            .values(ProxyName=PROXY_NAME, SourceUrl=SPY_HOLDINGS_URL)
            .returning(market_proxy.c.Id)
        )
        proxy_id = result.scalar_one()
        await session.commit()

    current = await session.execute(
        select(market_weight.c.SnapshotDate)
        .where(market_weight.c.ProxyId == proxy_id)
        .limit(1)
    )
    current = current.scalar()

    if current != as_of:
        await session.execute(
            delete(market_weight).where(market_weight.c.ProxyId == proxy_id)
        )
        await session.execute(
            insert(market_weight),
            [
                {
                    "ProxyId": proxy_id,
                    "Ticker": ticker,
                    "Weight": weight,
                    "SnapshotDate": as_of,
                }
                for ticker, weight in weights.items()
            ],
        )
        await session.commit()
        logger.info("Snapshotted %s SPY weights as of %s.", len(weights), as_of)

    return weights
