import asyncio
import logging
import os
from datetime import datetime
from itertools import batched
from random import uniform
from typing import Any

import finnhub

from app.schemas.news import NewsArticle, NewsCategory
from app.schemas.stock import StockBasicFinancials, Ticker

_BASIC_FINANCIALS_TICKER_LIMIT = 10 

logger = logging.getLogger(__name__)

def _client() -> finnhub.Client:
    api_key = os.environ.get("FINNHUB_API_KEY")
    if not api_key:
        raise RuntimeError("Finnhub API key is undefined.")
    return finnhub.Client(api_key=api_key)


def _transform_metrics(metric: dict[str, Any]) -> StockBasicFinancials:
    return StockBasicFinancials(
        peTTM=metric.get("peTTM"),
        forwardPE=metric.get("forwardPE"),
        pb=metric.get("pb"),
        priceToSalesTTM=metric.get("psTTM"),
        pegTTM=metric.get("pegTTM"),
        evToEBITDA=metric.get("evEbitdaTTM"),
        evToRevenue=metric.get("evRevenueTTM"),
        marketCap=metric.get("marketCapitalization"),
        enterpriseValue=metric.get("enterpriseValue"),
        epsTTM=metric.get("epsTTM"),
        roe=metric.get("roeRfy"),
        netProfitMargin=metric.get("netProfitMarginAnnual"),
        grossMargin=metric.get("grossMarginAnnual"),
        operatingMargin=metric.get("operatingMarginAnnual"),
        revenueGrowth=metric.get("revenueGrowthTTMYoy"),
        epsGrowth=metric.get("epsGrowthTTMYoy"),
        debtToEquity=metric.get("totalDebt/totalEquityAnnual"),
        currentRatio=metric.get("currentRatioAnnual"),
        quickRatio=metric.get("quickRatioAnnual"),
        interestCoverage=metric.get("netInterestCoverageAnnual"),
        bookValue=metric.get("bookValuePerShareAnnual"),
        revenuePerShare=metric.get("revenuePerShareAnnual"),
        dividendPerShare=metric.get("dividendPerShareAnnual"),
        divYieldTTM=metric.get("currentDividendYieldTTM"),
        payoutRatio=metric.get("payoutRatioAnnual"),
        yearHigh=metric.get("52WeekHigh"),
        yearLow=metric.get("52WeekLow"),
        adtv10Day=metric.get("10DayAverageTradingVolume"),
        beta=metric.get("beta"),
    )


async def get_market_news(category: NewsCategory) -> list[NewsArticle]:
    client = _client()
    articles = await asyncio.to_thread(client.general_news, category, min_id=0)
    return [
        NewsArticle(
            id=article["id"],
            headline=article["headline"],
            datetime=datetime.fromtimestamp(article["datetime"]),
            url=article["url"],
            source=article["source"],
            category=article.get("category"),
            image=article.get("image"),
            summary=article.get("summary"),
        )
        for article in articles
    ]


async def get_financials(tickers: list[Ticker]) -> dict[Ticker, StockBasicFinancials]:
    
    financials: dict[Ticker, StockBasicFinancials] = {} 
    max_tries = 10

    async def fetch_with_backoff(ticker: Ticker, tries: int, delay: float) -> dict[Ticker, StockBasicFinancials] | None:
        await asyncio.sleep(delay)
        if tries > max_tries:
            raise RuntimeError("Could not fetch fundamentals data") 
        try:
            result = await get_financials_for_ticker(ticker)
            return result
        except finnhub.FinnhubAPIException as e:
            if e.status_code == 429: # pyright: ignore[reportUnknownMemberType]
                jittered_delay = 0.5 * 2**tries + uniform(0, 0.25*2**10)
                logger.info(f"Rate limit hit on try {tries}, retrying with {jittered_delay:.2f}s delay")
                return await fetch_with_backoff(ticker, tries + 1, jittered_delay)
            else:
                raise

    if len(tickers) > _BASIC_FINANCIALS_TICKER_LIMIT:

        n_batches = (len(tickers) + _BASIC_FINANCIALS_TICKER_LIMIT - 1) // _BASIC_FINANCIALS_TICKER_LIMIT
        logger.info(f"Starting batched financials retrieval with {n_batches} batches...")
        batches = batched(tickers, _BASIC_FINANCIALS_TICKER_LIMIT)
        for batch_no, batch in enumerate(batches, start=1):
            batch_results = await asyncio.gather(*[fetch_with_backoff(ticker, 0, 0.0) for ticker in batch])
            logger.info(f"Batch {batch_no} complete.")
            for result in batch_results:
                if result is not None:
                    financials |= result
    else:
        results = await asyncio.gather(*[fetch_with_backoff(ticker, 0, 0.0) for ticker in tickers])
        for result in results:
            if result is not None:
                financials |= result
    return financials

async def get_financials_for_ticker(ticker: Ticker) -> dict[Ticker, StockBasicFinancials]:
    client = _client()

    ticker_financials: dict[Ticker, StockBasicFinancials] = {}
    data = await asyncio.to_thread(
        client.company_basic_financials, ticker.symbol, "all"
    )
    metric = data.get("metric")
    if not metric:
        ticker_financials[ticker] = StockBasicFinancials() 
    else:
        ticker_financials[ticker] = _transform_metrics(metric)
    return ticker_financials

