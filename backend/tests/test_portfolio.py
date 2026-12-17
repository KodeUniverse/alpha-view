import numpy as np
import pandas as pd
import pytest

from app.optimization.portfolio import (
    View,
    black_litterman_portfolio,
    incomplete_symbols,
)


# --- Synthetic market: one common factor plus idiosyncratic noise ---


def synthetic_market(seed: int = 0) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(seed)
    names = ["A", "B", "C", "D"]
    n_days = 750
    dates = pd.bdate_range("2023-01-02", periods=n_days)
    factor = rng.normal(0.0004, 0.01, n_days)
    betas = rng.uniform(0.6, 1.4, len(names))
    idio = rng.normal(0.0002, 0.012, (n_days, len(names)))
    asset_returns = factor[:, None] * betas + idio
    prices = pd.DataFrame(
        100 * np.cumprod(1 + asset_returns, axis=0), index=dates, columns=names
    )
    weights = pd.Series([0.4, 0.3, 0.2, 0.1], index=names)
    return prices, weights


# --- Item 1: posterior collapses to prior when views carry no confidence ---


def test_negligible_confidence_returns_prior():
    prices, weights = synthetic_market()
    views = [View({"A": 1.0}, expected=0.50, confidence=1e-6)]

    result = black_litterman_portfolio(prices, weights, views)

    assert np.allclose(result.posterior, result.prior, atol=1e-4)


# --- Item 2: a confident view moves the posterior toward the view ---


def test_confident_view_pulls_posterior_toward_expected():
    prices, weights = synthetic_market()
    views = [View({"A": 1.0}, expected=0.40, confidence=0.9)]

    result = black_litterman_portfolio(prices, weights, views)

    prior_a = result.prior["A"]
    post_a = result.posterior["A"]
    assert prior_a < post_a < 0.40


# --- Item 3: relative views are encoded as a difference ---


def test_relative_view_widens_spread():
    prices, weights = synthetic_market()
    views = [View({"A": 1.0, "B": -1.0}, expected=0.10, confidence=0.9)]

    result = black_litterman_portfolio(prices, weights, views)

    prior_spread = result.prior["A"] - result.prior["B"]
    post_spread = result.posterior["A"] - result.posterior["B"]
    assert post_spread > prior_spread


# --- Item 4: optimiser output is long-only and fully invested ---


def test_weights_are_long_only_and_sum_to_one():
    prices, weights = synthetic_market()
    views = [View({"A": 1.0}, expected=0.30, confidence=0.5)]

    result = black_litterman_portfolio(prices, weights, views)

    assert (result.weights >= 0).all()
    assert result.weights.sum() == pytest.approx(1.0, abs=1e-4)
    assert list(result.weights.index) == list(prices.columns)


# --- Item 5: no views reproduces the market weights (reverse optimisation) ---


def test_no_views_reproduces_market_weights():
    prices, weights = synthetic_market()

    result = black_litterman_portfolio(prices, weights, [])

    assert np.allclose(result.posterior, result.prior)
    assert np.allclose(result.weights, weights / weights.sum(), atol=1e-2)


# --- Item 6: input validation ---


def test_view_on_unknown_ticker_raises():
    prices, weights = synthetic_market()
    views = [View({"ZZZ": 1.0}, expected=0.10, confidence=0.5)]

    with pytest.raises(ValueError, match="outside the universe"):
        black_litterman_portfolio(prices, weights, views)


def test_incomplete_symbols_detects_gaps():
    prices, _ = synthetic_market()
    prices.iloc[:100, 0] = np.nan

    assert incomplete_symbols(prices) == ["A"]


# --- Item 7: exclusion of tickers with missing data ---


def test_excluded_price_recorded_on_result():
    prices, weights = synthetic_market()
    views = [View({"A": 1.0}, expected=0.30, confidence=0.5)]

    result = black_litterman_portfolio(
        prices.drop(columns="B"), weights.drop(index="B"), views, excluded_price=["B"]
    )

    assert result.excluded_price == ["B"]
    assert "B" not in result.prior.index
    assert list(result.weights.index) == ["A", "C", "D"]


def test_excluded_price_defaults_to_empty():
    prices, weights = synthetic_market()
    views = [View({"A": 1.0}, expected=0.30, confidence=0.5)]

    result = black_litterman_portfolio(prices, weights, views)

    assert result.excluded_price == []


def test_empty_universe_raises():
    prices, weights = synthetic_market()
    empty = prices.iloc[:, 0:0]

    with pytest.raises(ValueError, match="No tickers remain"):
        black_litterman_portfolio(empty, weights, [])
