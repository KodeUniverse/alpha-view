"""Black-Litterman portfolio model.

Pipeline: daily closes -> Ledoit-Wolf covariance -> CAPM prior (SPY as the market)
-> Idzorek posterior given subjective views -> long-only max-Sharpe weights on the
posterior.

Assumptions, all annualised with 252 trading days:
- The market is SPY. The prior is the CAPM-implied excess return
  ``pi_i = delta * cov(r_i, r_SPY)``, which needs only price data and no per-ticker
  fundamentals. This is the market prior under the single-index assumption, valid
  for a US-equity universe.
- Risk aversion (``delta``) is implied from SPY, with the risk-free rate passed in.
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
from app.schemas.stock import OHLCVData, Ticker

logger = logging.getLogger(__name__)

TRADING_DAYS = 252
MARKET_PROXY = "SPY"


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


def black_litterman_portfolio(
    prices: pd.DataFrame,
    market_prices: pd.Series,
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

    joint = pd.concat([prices, market_prices.rename(MARKET_PROXY)], axis=1)
    cov_all = risk_models.CovarianceShrinkage(joint, frequency=TRADING_DAYS).ledoit_wolf()
    cov = cov_all.loc[assets, assets]

    risk_aversion = float(
        black_litterman.market_implied_risk_aversion(
            market_prices, frequency=TRADING_DAYS, risk_free_rate=risk_free_rate
        )
    )
    # CAPM prior with SPY as the market: pi_i = delta * cov(r_i, r_SPY).
    cross_cov = cov_all.loc[assets, MARKET_PROXY]
    market_var = cov_all.loc[MARKET_PROXY, MARKET_PROXY]
    beta = pd.Series(cross_cov.to_numpy() / market_var, index=assets)
    prior = pd.Series(risk_aversion * cross_cov.to_numpy(), index=assets)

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
    tickers: list[Ticker],
    start: datetime,
    end: datetime,
    views: list[View],
    tau: float = 0.05,
    risk_free_rate: float = 0.0,
) -> BlackLittermanResult:
    symbols = [t.symbol for t in tickers]
    bars = await get_bars([*tickers, Ticker(symbol=MARKET_PROXY)], "daily", start, end)
    closes = closes_frame(bars)
    if MARKET_PROXY not in closes.columns:
        raise ValueError(f"No daily bars returned for market proxy {MARKET_PROXY}.")

    excluded_price = [s for s in symbols if s not in closes.columns]
    keep = [s for s in symbols if s not in excluded_price]
    if excluded_price:
        logger.info(
            "Excluded %s tickers with no daily bars: %s",
            len(excluded_price),
            ", ".join(excluded_price),
        )
    require_complete_closes(closes[[*keep, MARKET_PROXY]])
    return black_litterman_portfolio(
        closes[keep],
        closes[MARKET_PROXY],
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
    )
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
        print(f"excluded (no daily bars): {', '.join(result.excluded_price)}")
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
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    asyncio.run(main())
