import io

import pandas as pd
import pytest

from app.routers.weights import _parse_spy_holdings


def _bijective(n: int) -> str:
    s = ""
    n += 1
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _make_xlsx(rows: list[list[object]]) -> bytes:
    width = max(len(r) for r in rows)
    padded = [list(r) + [None] * (width - len(r)) for r in rows]
    df = pd.DataFrame(padded)
    buf = io.BytesIO()
    df.to_excel(buf, index=False, header=False)
    return buf.getvalue()


def _ssga_rows(n: int) -> list[list[object]]:
    rows = [
        ["Fund Name:", "State Street SPDR S&P 500 ETF Trust"],
        ["Ticker Symbol:", "SPY"],
        ["Holdings:", "As of 16-Dec-2026"],
        [None],
        ["Name", "Ticker", "Identifier", "SEDOL", "Weight", "Sector", "Shares Held", "Local Currency"],
    ]
    for i in range(n):
        # Prefix with "T" so no generated ticker collides with a pandas NA keyword
        # (e.g. "NA"), which read_excel would coerce to NaN.
        rows.append([f"COMPANY {i}", "T" + _bijective(i), str(i), str(i), "1.0", "-", "1", "USD"])
    rows.append([None])
    rows.append(["Distributor: footer", None, None, None, None, None, None, None])
    return rows


def test_parse_spy_holdings_normalizes_and_extracts_date():
    content = _make_xlsx(_ssga_rows(500))

    weights, as_of = _parse_spy_holdings(content)

    assert len(weights) == 500
    assert as_of.strftime("%Y-%m-%d") == "2026-12-16"
    assert weights["TA"] == pytest.approx(1 / 500)
    assert sum(weights.values()) == pytest.approx(1.0)


def test_parse_spy_holdings_rejects_wrong_count():
    content = _make_xlsx(_ssga_rows(10))

    with pytest.raises(ValueError, match="Unexpected SPY holdings count"):
        _parse_spy_holdings(content)
