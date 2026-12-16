import logging

from fastapi import APIRouter, HTTPException

from app.providers import finnhub
from app.schemas.stock import StockBasicFinancials, Ticker

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/financials/{ticker}")
async def get_financials(ticker: str) -> StockBasicFinancials:
    ticker = ticker.strip()
    if not ticker:
        raise HTTPException(400, "No ticker provided.")

    try:
        ticker_obj = Ticker(symbol=ticker)
        result = await finnhub.get_financials_for_ticker(ticker_obj)
        return result[ticker_obj]
    except Exception as e:
        logger.exception("Failed to fetch financials from Finnhub.")
        raise HTTPException(502, f"Failed fetching financials from Finnhub for {ticker}.") from e


