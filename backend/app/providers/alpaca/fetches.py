import asyncio
import logging
from datetime import datetime
from itertools import batched

from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical.stock import StockHistoricalDataClient
from alpaca.data.models import BarSet
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import AssetClass, AssetStatus
from alpaca.trading.requests import GetAssetsRequest

from app.schemas.stock import Frequency, MarketClock, OHLCVData, Ticker

from .auth import get_credentials

logger = logging.getLogger(__name__)

FREQ_MAP: dict[Frequency, TimeFrame] = {
    "intraday": TimeFrame(1, TimeFrameUnit.Minute),
    "daily": TimeFrame(1, TimeFrameUnit.Day),
    "weekly": TimeFrame(1, TimeFrameUnit.Week),
    "monthly": TimeFrame(1, TimeFrameUnit.Month),
}

_BAR_REQ_LIMIT = 1000

def _trading_client() -> TradingClient:
    api_key, api_secret = get_credentials()
    return TradingClient(api_key, api_secret, paper=True)


def _data_client() -> StockHistoricalDataClient:
    api_key, api_secret = get_credentials()
    return StockHistoricalDataClient(api_key, api_secret)


async def probe_credentials() -> None:
    """Validate Alpaca credentials at startup. Raises on auth failure."""
    client = _trading_client()
    await asyncio.to_thread(client.get_account)


async def get_symbol_list() -> list[Ticker]:
    client = _trading_client()
    request = GetAssetsRequest(
        status=AssetStatus.ACTIVE,
        asset_class=AssetClass.US_EQUITY,
    )
    assets = await asyncio.to_thread(client.get_all_assets, request)
    return [
        Ticker(
            symbol=asset.symbol,
            name=asset.name,
            exchange=asset.exchange.value if asset.exchange else None,
        )
        for asset in assets
    ]

async def _req_bars(
    tickers: list[Ticker],
    freq: Frequency,
    start: datetime,
    end: datetime,
    adjustment: Adjustment = Adjustment.ALL

) -> dict[str, list[OHLCVData]]:
    client = _data_client()
    request = StockBarsRequest(
        symbol_or_symbols=[t.symbol for t in tickers],
        timeframe=FREQ_MAP[freq],
        start=start,
        end=end,
        adjustment=adjustment,
        feed=DataFeed.IEX,
    )
    bar_set = await asyncio.to_thread(client.get_stock_bars, request)
    if not isinstance(bar_set, BarSet):
        raise TypeError(f"Expected BarSet from Alpaca, got {type(bar_set)}")

    symbol_bars: dict[str, list[OHLCVData]] = {}
    for symbol, bars in bar_set.data.items():
        symbol_bars[symbol] = [
            OHLCVData(
                time=bar.timestamp,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                symbol=symbol,
                frequency=freq,
            )
            for bar in bars
        ]
    return symbol_bars

async def get_bars(
    tickers: list[Ticker],
    freq: Frequency,
    start: datetime,
    end: datetime,
    adjustment: Adjustment = Adjustment.ALL
) -> dict[str, list[OHLCVData]]:
    bars: dict[str, list[OHLCVData]] = {}
    if len(tickers) > _BAR_REQ_LIMIT:
        n_batches = (len(tickers) + _BAR_REQ_LIMIT - 1) // _BAR_REQ_LIMIT
        logger.info(
            "Fetching %s bars for %s tickers in %s batches", freq, len(tickers), n_batches
        )
        for i, batch in enumerate(batched(tickers, _BAR_REQ_LIMIT), start=1):
            batch_tickers = list(batch)
            logger.info("Batch %s/%s: %s tickers", i, n_batches, len(batch_tickers))
            bars |= await _req_bars(batch_tickers, freq, start, end, adjustment)
    else:
        logger.info("Fetching %s bars for %s tickers", freq, len(tickers))
        bars = await _req_bars(tickers, freq, start, end, adjustment)

    return bars


async def get_bars_for_ticker(
    ticker: Ticker,
    freq: Frequency,
    start: datetime,
    end: datetime,
) -> list[OHLCVData]:
    bars = await get_bars([ticker], freq, start, end)
    return bars.get(ticker.symbol, [])


async def get_market_clock() -> MarketClock:
    client = _trading_client()
    clock = await asyncio.to_thread(client.get_clock)
    return MarketClock(
        is_open=clock.is_open,
        next_open=clock.next_open,
        next_close=clock.next_close,
    )
