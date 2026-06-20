from pathlib import Path

import pandas as pd


def _safe_div(a, b):
    try:
        if b and b != 0:
            return round(a / b, 4)
    except (TypeError, ZeroDivisionError):
        pass
    return None


def calculate_valuation(ticker: str, output_dir: str = "output") -> None:
    output_path = Path(output_dir)

    prices_file = output_path / f"{ticker}_prices.csv"
    summary_file = output_path / f"{ticker}_financials_10k_summary.csv"

    if not prices_file.exists() or not summary_file.exists():
        print(f"  [Valuation] Missing price or summary file for {ticker} — skipping")
        return

    print(f"  [Valuation] Calculating metrics for {ticker}...")

    prices = pd.read_csv(prices_file, index_col="Date", parse_dates=True)
    financials = pd.read_csv(summary_file, parse_dates=["end_date"])

    rows = []

    for _, fin in financials.iterrows():
        end_date = fin["end_date"]
        fy = fin.get("fiscal_year")

        # Price on or just before fiscal year end
        price = None
        nearby = prices.loc[:str(end_date.date())]
        if not nearby.empty:
            price = nearby["Close"].iloc[-1]

        row: dict = {"end_date": str(end_date.date()), "fiscal_year": fy}

        if price is not None:
            row["price_at_fy_end"] = round(float(price), 2)

            eps = fin.get("eps_basic")
            row["pe_ratio"] = _safe_div(price, eps) if eps and float(eps) > 0 else None

            equity = fin.get("stockholders_equity")
            shares = fin.get("shares_outstanding")
            if equity and shares and float(shares) > 0:
                bps = float(equity) / float(shares)
                row["book_value_per_share"] = round(bps, 4)
                row["pb_ratio"] = _safe_div(price, bps) if bps > 0 else None

            if shares:
                row["market_cap"] = round(float(price) * float(shares), 0)

        net_income = fin.get("net_income")
        equity = fin.get("stockholders_equity")
        assets = fin.get("total_assets")
        liabilities = fin.get("total_liabilities")
        operating_income = fin.get("operating_income")
        revenue = fin.get("revenue")

        row["roe_pct"] = (
            _safe_div(float(net_income) * 100, float(equity))
            if pd.notna(net_income) and pd.notna(equity) and float(equity) > 0
            else None
        )
        row["roa_pct"] = (
            _safe_div(float(net_income) * 100, float(assets))
            if pd.notna(net_income) and pd.notna(assets) and float(assets) > 0
            else None
        )
        row["debt_to_equity"] = (
            _safe_div(float(liabilities), float(equity))
            if pd.notna(liabilities) and pd.notna(equity) and float(equity) > 0
            else None
        )
        row["operating_margin_pct"] = (
            _safe_div(float(operating_income) * 100, float(revenue))
            if pd.notna(operating_income) and pd.notna(revenue) and float(revenue) > 0
            else None
        )
        row["net_margin_pct"] = (
            _safe_div(float(net_income) * 100, float(revenue))
            if pd.notna(net_income) and pd.notna(revenue) and float(revenue) > 0
            else None
        )

        rows.append(row)

    if rows:
        val_df = pd.DataFrame(rows)
        val_path = output_path / f"{ticker}_valuation.csv"
        val_df.to_csv(val_path, index=False)
        print(f"  [Valuation] {len(val_df)} rows → {val_path}")
