"""Black-Litterman portfolio model.

Pipeline: daily closes -> Ledoit-Wolf covariance -> market-cap-weighted prior
(reverse optimisation of the S&P 500 weights) -> Idzorek posterior given subjective
views -> long-only max-Sharpe weights on the posterior.

Assumptions, all annualised with 252 trading days:
- The universe is the S&P 500 (the SPY constituents). The prior is the
  market-implied equilibrium return ``Pi = delta * Sigma * w_mkt``, where ``w_mkt``
  are the SPY constituent weights, so that with no views the optimiser recovers the
  cap-weighted portfolio.
- Risk aversion (``delta``) is implied from the cap-weighted portfolio's returns,
  with the risk-free rate passed in.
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
from pypfopt import EfficientFrontier, risk_models
from pypfopt.black_litterman import BlackLittermanModel

from app.providers.alpaca.fetches import get_bars
from app.schemas.stock import OHLCVData, Ticker

logger = logging.getLogger(__name__)

TRADING_DAYS = 252


@dataclass(frozen=True)
class View:
    """An investor's subjective view, expressed as a linear equation on returns.

    A view asserts ``weights . r = expected``, where ``r`` is the vector of annual
    asset returns. For example, ``{"AAPL": 1.0, "HD": -1.0}`` with ``expected=0.10``
    reads as ``r_AAPL - r_HD = 10%`` per year.

    In Black-Litterman terms this is one row of the pick matrix ``P`` plus the
    matching entry of ``Q``: ``weights`` is the ``P`` row, ``expected`` is ``Q``,
    and ``confidence`` drives the view's uncertainty ``Omega`` via Idzorek's method.
    """

    # Coefficients of the linear combination (one row of P). Maps each symbol to
    # its weight in the view, e.g. {"AAPL": 1.0, "HD": -1.0}. Coefficients need
    # not sum to 0 or 1.
    weights: dict[str, float]

    # Annualized expected return of that combination (the Q entry). For a relative
    # view this is the expected spread, not a per-asset return.
    expected: float

    # Investor's certainty in [0, 1]. Scales the view's uncertainty Omega relative
    # to the prior variance of that same combination (Idzorek): 0 = ignore the
    # view, 0.5 = the view's uncertainty is equal to the prior's uncertainty,
    # 1 = treat it as certain.
    confidence: float


@dataclass(frozen=True)
class BlackLittermanResult:
    risk_aversion: float
    prior: pd.Series
    posterior: pd.Series
    beta: pd.Series
    cov: pd.DataFrame
    weights: pd.Series
    expected_return: float
    volatility: float
    sharpe: float
    excluded_price: list[str]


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


def incomplete_symbols(closes: pd.DataFrame) -> list[str]:
    """Symbols with a missing bar somewhere in the (union-indexed) window."""
    return [s for s in closes.columns if closes[s].isna().any()]


def black_litterman_portfolio(
    prices: pd.DataFrame,
    market_weights: pd.Series,
    views: list[View],
    excluded_price: list[str] | None = None,
    tau: float = 0.05,
    risk_free_rate: float = 0.0,
) -> BlackLittermanResult:
    assets = list(prices.columns)
    if not assets:
        raise ValueError("No tickers remain after exclusion; cannot run Black-Litterman.")
    unknown = {s for view in views for s in view.weights} - set(assets)
    if unknown:
        raise ValueError(f"Views reference tickers outside the universe: {sorted(unknown)}")

    mkt_weights = market_weights.reindex(assets).fillna(0.0)
    mkt_weights = mkt_weights / mkt_weights.sum()

    cov = risk_models.CovarianceShrinkage(prices, frequency=TRADING_DAYS).ledoit_wolf()

    # Market-implied risk aversion from the cap-weighted portfolio's own returns.
    market_returns = prices.pct_change().dropna() @ mkt_weights
    risk_aversion = float(
        (market_returns.mean() * TRADING_DAYS - risk_free_rate)
        / (market_returns.var() * TRADING_DAYS)
    )

    # Market-cap-weighted prior: Pi = delta * Sigma * w_mkt (reverse optimisation).
    cross_cov = cov.dot(mkt_weights)
    prior = pd.Series(risk_aversion * cross_cov.to_numpy(), index=assets, name="prior")

    # Beta against the cap-weighted market portfolio.
    market_var = float(mkt_weights @ cov @ mkt_weights)
    beta = pd.Series((cross_cov / market_var).to_numpy(), index=assets, name="beta")

    if views:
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
    else:
        posterior = prior
        post_cov = cov

    frontier = EfficientFrontier(posterior, post_cov, weight_bounds=(0, 1))
    frontier.max_sharpe(risk_free_rate=risk_free_rate)
    weights = pd.Series(frontier.clean_weights()).reindex(assets)
    expected_return, volatility, sharpe = frontier.portfolio_performance(
        risk_free_rate=risk_free_rate
    )

    return BlackLittermanResult(
        risk_aversion=risk_aversion,
        prior=prior,
        posterior=posterior,
        beta=beta,
        cov=cov,
        weights=weights,
        expected_return=expected_return,
        volatility=volatility,
        sharpe=sharpe,
        excluded_price=list(excluded_price or []),
    )


async def run(
    market_weights: dict[str, float],
    start: datetime,
    end: datetime,
    views: list[View],
    tau: float = 0.05,
    risk_free_rate: float = 0.0,
) -> BlackLittermanResult:
    tickers = [Ticker(symbol=s) for s in market_weights]
    bars = await get_bars(tickers, "daily", start, end)
    closes = closes_frame(bars)

    no_bars = [s for s in market_weights if s not in closes.columns]
    gappy = incomplete_symbols(closes)
    excluded_price = sorted(no_bars + gappy)
    keep = [s for s in market_weights if s not in excluded_price]

    if excluded_price:
        logger.info(
            "Excluded %s tickers with missing/incomplete daily bars: %s",
            len(excluded_price),
            ", ".join(excluded_price),
        )
    if not keep:
        raise ValueError("No tickers remain after exclusion; cannot run Black-Litterman.")

    weights = pd.Series(market_weights).loc[keep]
    weights = weights / weights.sum()

    return black_litterman_portfolio(
        closes[keep],
        weights,
        views,
        excluded_price=excluded_price,
        tau=tau,
        risk_free_rate=risk_free_rate,
    )


def report(result: BlackLittermanResult) -> None:
    table = pd.DataFrame(
        {
            "beta": result.beta,
            "prior_return": result.prior,
            "posterior_return": result.posterior,
            "bl_weight": result.weights,
        }
    ).sort_values("bl_weight", ascending=False)
    print(
        table.to_string(
            formatters={
                "beta": "{:.2f}".format,
                "prior_return": "{:.2%}".format,
                "posterior_return": "{:.2%}".format,
                "bl_weight": "{:.2%}".format,
            }
        )
    )
    if result.excluded_price:
        print(f"excluded (missing/incomplete daily bars): {', '.join(result.excluded_price)}")
    print(f"risk aversion (delta): {result.risk_aversion:.3f}")
    print(
        f"BL max-Sharpe (model-implied): E[r] {result.expected_return:.2%}, "
        f"vol {result.volatility:.2%}, Sharpe {result.sharpe:.2f}"
    )


# Placeholder confidences. They are subjective inputs and should be set deliberately.
VIEWS = [
    View({"SNDK": 1.0}, expected=0.20, confidence=0.5),
    View({"NVDA": 1.0}, expected=0.20, confidence=0.5),
    View({"AAPL": 1.0, "HD": -1.0}, expected=0.10, confidence=0.5),
]

START = datetime(2025, 3, 3)
TAU = 0.05
RISK_FREE_RATE = 0.0


async def _load_spy_weights() -> dict[str, float]:
    """Load the latest SPY weight snapshot from the MarketWeight table."""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.database import AlphaDatabase
    from app.database.market import market_proxy, market_weight

    async with AsyncSession(AlphaDatabase) as session:
        proxy_id = await session.execute(
            select(market_proxy.c.Id).where(market_proxy.c.ProxyName == "SPY")
        )
        proxy_id = proxy_id.scalar()
        if proxy_id is None:
            raise RuntimeError("No SPY proxy in the database; hit GET /api/weights/spy first.")
        rows = await session.execute(
            select(market_weight.c.Ticker, market_weight.c.Weight).where(
                market_weight.c.ProxyId == proxy_id
            )
        )
        weights = dict(rows.all())
        if not weights:
            raise RuntimeError("No SPY weight snapshot; hit GET /api/weights/spy first.")
        return weights


async def main() -> None:
    end = datetime.combine(date.today(), datetime.min.time())
    market_weights = await _load_spy_weights()
    result = await run(
        market_weights,
        START,
        end,
        VIEWS,
        tau=TAU,
        risk_free_rate=RISK_FREE_RATE,
    )
    report(result)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    asyncio.run(main())
