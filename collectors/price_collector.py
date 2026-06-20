import time
from pathlib import Path

import pandas as pd
import yfinance as yf


def collect_prices(ticker: str, output_dir: str = "output") -> None:
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    print(f"  [Price] Downloading {ticker} history from Yahoo Finance...")

    t = yf.Ticker(ticker)
    df = t.history(period="max", auto_adjust=True)

    if df.empty:
        print(f"  [Price] WARNING: No price data returned for {ticker}")
        return

    # Strip timezone so CSV is clean
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    df.index.name = "Date"

    # Moving averages (price)
    df["MA5"] = df["Close"].rolling(5).mean()
    df["MA20"] = df["Close"].rolling(20).mean()
    df["MA60"] = df["Close"].rolling(60).mean()
    df["MA120"] = df["Close"].rolling(120).mean()
    df["MA240"] = df["Close"].rolling(240).mean()
    # Volume moving average
    df["VMA20"] = df["Volume"].rolling(20).mean()

    cols = ["Open", "High", "Low", "Close", "Volume",
            "MA5", "MA20", "MA60", "MA120", "MA240", "VMA20"]
    df = df[[c for c in cols if c in df.columns]].round(4)

    prices_path = output_path / f"{ticker}_prices.csv"
    df.to_csv(prices_path)

    start_date = df.index[0].date() if hasattr(df.index[0], "date") else df.index[0]
    end_date = df.index[-1].date() if hasattr(df.index[-1], "date") else df.index[-1]
    print(f"  [Price] {len(df):,} rows ({start_date} → {end_date}) → {prices_path}")

    # Split history
    try:
        splits = t.splits
        if splits is not None and not splits.empty:
            if splits.index.tz is not None:
                splits.index = splits.index.tz_localize(None)
            splits_path = output_path / f"{ticker}_splits.csv"
            splits.to_frame("split_ratio").to_csv(splits_path)
            print(f"  [Price] {len(splits)} split event(s) → {splits_path}")
    except Exception as e:
        print(f"  [Price] WARNING: Could not fetch split history: {e}")

    time.sleep(1)  # Avoid hammering Yahoo Finance
