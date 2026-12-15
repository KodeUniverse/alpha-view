"""Black-Litterman portfolio prototype.

Pipeline: daily closes -> Ledoit-Wolf covariance -> market-implied prior (reverse
optimisation of market-cap weights) -> Idzorek posterior given subjective views ->
long-only max-Sharpe weights on the posterior.

Assumptions, all annualised with 252 trading days:
- The market portfolio is the universe's own market-cap weights. A 9-name universe
  is a poor stand-in for the market, so the prior is only as good as that proxy.
- Risk aversion is implied from SPY, with the risk-free rate passed in.
- Closes are split-adjusted only. The Alpaca provider does not apply dividend
  adjustment, so returns for dividend payers are price returns, not total returns.
- Views are expected annual simple returns. Confidence is in (0, 1].
- Expected returns, volatility and Sharpe are model-implied. They are not backtested.
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, datetime

import numpy as np
import pandas as pd
from pypfopt import EfficientFrontier, black_litterman, risk_models
from pypfopt.black_litterman import BlackLittermanModel

from app.providers.alpaca.fetches import get_bars
from app.providers.finnhub import get_basic_financials
from app.schemas.stock import OHLCVData, Ticker

logger = logging.getLogger(__name__)

TRADING_DAYS = 252
MARKET_PROXY = "SPY"


@dataclass(frozen=True)
class View:
    """An expected annual return on a linear combination of assets.

    `{"AAPL": 1.0, "HD": -1.0}` with expected=0.10 reads as r_AAPL - r_HD = 10%.
    """

    weights: dict[str, float]
    expected: float
    confidence: float


@dataclass(frozen=True)
class BlackLittermanResult:
    market_weights: pd.Series
    risk_aversion: float
    prior: pd.Series
    posterior: pd.Series
    cov: pd.DataFrame
    weights: pd.Series
    expected_return: float
    volatility: float
    sharpe: float


def closes_frame(bars: dict[str, list[OHLCVData]]) -> pd.DataFrame:
    columns = {
        symbol: pd.Series(
            [b.close for b in rows],
            index=pd.to_datetime([b.time.date() for b in rows]),
            dtype=float,
        )
        for symbol, rows in bars.items()
        if rows
    }
    return pd.DataFrame(columns).sort_index()


def require_complete_closes(closes: pd.DataFrame) -> None:
    gaps = closes.isna().sum()
    gaps = gaps[gaps > 0]
    if gaps.empty:
        return
    details = ", ".join(
        f"{symbol} ({count} sessions missing, first bar {closes[symbol].first_valid_index():%Y-%m-%d})"
        for symbol, count in gaps.items()
    )
    raise ValueError(
        f"Incomplete daily closes over the window: {details}. "
        "Shorten the window or drop the ticker. Gaps are not filled."
    )


async def fetch_market_caps(tickers: list[Ticker]) -> pd.Series:
    financials = await asyncio.gather(*(get_basic_financials(t) for t in tickers))
    caps: dict[str, float | None] = {
        t.symbol: f.marketCap if f else None for t, f in zip(tickers, financials)
    }
    bad = [symbol for symbol, cap in caps.items() if cap is None or cap <= 0]
    if bad:
        raise ValueError(f"Finnhub returned no positive market cap for: {', '.join(bad)}")
    return pd.Series(caps, dtype=float)


def black_litterman_portfolio(
    prices: pd.DataFrame,
    market_prices: pd.Series,
    market_caps: pd.Series,
    views: list[View],
    tau: float = 0.05,if missing:
    raise ValueError(f"No market cap for {missing}")
    risk_free_rate: float = 0.0,
) -> BlackLittermanResult:
    assets = list(prices.columns)
    if not set(assets) <= set(market_caps.index):
        raise ValueError("market_caps is missing tickers present in prices")
    unknown = {s for view in views for s in view.weights} - set(assets)
    if unknown:
        raise ValueError(f"Views reference tickers outside the universe: {sorted(unknown)}")

    caps = market_caps.loc[assets]
    cov = risk_models.CovarianceShrinkage(prices, frequency=TRADING_DAYS).ledoit_wolf()
    risk_aversion = float(
        black_litterman.market_implied_risk_aversion(
            market_prices, frequency=TRADING_DAYS, risk_free_rate=risk_free_rate
        )
    )
    market_weights = caps / caps.sum()
    prior = pd.Series(
        black_litterman.market_implied_prior_returns(
            caps, risk_aversion, cov, risk_free_rate=risk_free_rate
        ),
        index=assets,
    )

    picks = pd.DataFrame(0.0, index=range(len(views)), columns=assets)
    for i, view in enumerate(views):
        for symbol, weight in view.weights.items():
            picks.loc[i, symbol] = weight
    bl = BlackLittermanModel(
        cov,
        pi=prior,
        P=picks.to_numpy(),
        Q=np.array([v.expected for v in views]),
        omega="idzorek",
        view_confidences=[v.confidence for v in views],
        tau=tau,
    )
    posterior = bl.bl_returns()
    post_cov = bl.bl_cov()

    frontier = EfficientFrontier(posterior, post_cov, weight_bounds=(0, 1))
    frontier.max_sharpe(risk_free_rate=risk_free_rate)
    weights = pd.Series(frontier.clean_weights()).reindex(assets)
    expected_return, volatility, sharpe = frontier.portfolio_performance(
        risk_free_rate=risk_free_rate
    )

    return BlackLittermanResult(
        market_weights=market_weights,
        risk_aversion=risk_aversion,
        prior=prior,
        posterior=posterior,
        cov=cov,
        weights=weights,
        expected_return=expected_return,
        volatility=volatility,
        sharpe=sharpe,
    )


async def run(
    tickers: list[Ticker],
    start: datetime,
    end: datetime,
    views: list[View],
    tau: float = 0.05,
    risk_free_rate: float = 0.0,
) -> BlackLittermanResult:
    symbols = [t.symbol for t in tickers]
    bars, market_caps = await asyncio.gather(
        get_bars([*tickers, Ticker(symbol=MARKET_PROXY)], "daily", start, end),
        fetch_market_caps(tickers),
    )
    closes = closes_frame(bars)
    missing = [s for s in [*symbols, MARKET_PROXY] if s not in closes.columns]
    if missing:
        raise ValueError(f"No daily bars returned for: {', '.join(missing)}")
    require_complete_closes(closes)
    return black_litterman_portfolio(
        closes[symbols],
        closes[MARKET_PROXY],
        market_caps,
        views,
        tau=tau,
        risk_free_rate=risk_free_rate,
    )


def report(result: BlackLittermanResult) -> None:
    table = pd.DataFrame(
        {
            "market_weight": result.market_weights,
            "prior_return": result.prior,
            "posterior_return": result.posterior,
            "bl_weight": result.weights,
        }
    )
    print(table.to_string(formatters={c: "{:.2%}".format for c in table.columns}))
    print(f"risk aversion (delta): {result.risk_aversion:.3f}")
    print(
        f"BL max-Sharpe (model-implied): E[r] {result.expected_return:.2%}, "
        f"vol {result.volatility:.2%}, Sharpe {result.sharpe:.2f}"
    )


TICKERS = ["AAPL", "HD", "BBIO", "REGN", "NVDA", "SNDK", "AMZN", "WMT", "JPM"]

# Placeholder confidences. They are subjective inputs and should be set deliberately.
VIEWS = [
    View({"SNDK": 1.0}, expected=0.20, confidence=0.5),
    View({"NVDA": 1.0}, expected=0.20, confidence=0.5),
    View({"AAPL": 1.0, "HD": -1.0}, expected=0.10, confidence=0.5),
]

# SNDK began trading as a standalone listing on 2025-02-25, so a shared window starts
# after that. Starting earlier fails with an incomplete-closes error.
START = datetime(2025, 3, 3)
TAU = 0.05
RISK_FREE_RATE = 0.0


async def main() -> None:
    end = datetime.combine(date.today(), datetime.min.time())
    result = await run(
        [Ticker(symbol=s) for s in TICKERS],
        START,
        end,
        VIEWS,
        tau=TAU,
        risk_free_rate=RISK_FREE_RATE,
    )
    report(result)


if __name__ == "__main__":
    asyncio.run(main())
