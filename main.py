import argparse
from pathlib import Path

from calculators.valuation import calculate_valuation
from collectors.financial_collector import collect_financials
from collectors.price_collector import collect_prices


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Collect 10+ years of US stock price & financial data using free APIs.\n"
            "  Price data  : Yahoo Finance (yfinance) — 20+ years, no API key\n"
            "  Financials  : SEC EDGAR — all 10-K/10-Q filings, no API key\n"
            "  Valuation   : calculated from the above (P/E, P/B, ROE, ROA, ...)\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("tickers", nargs="+", help="One or more US stock tickers (e.g. AAPL MSFT)")
    parser.add_argument("--output-dir", default="output", help="Directory for output files (default: output)")
    parser.add_argument("--skip-prices", action="store_true")
    parser.add_argument("--skip-financials", action="store_true")
    parser.add_argument("--skip-valuation", action="store_true")
    args = parser.parse_args()

    Path(args.output_dir).mkdir(exist_ok=True)

    for raw_ticker in args.tickers:
        ticker = raw_ticker.upper()
        print(f"\n{'='*55}")
        print(f"  {ticker}")
        print(f"{'='*55}")

        if not args.skip_prices:
            try:
                collect_prices(ticker, args.output_dir)
            except Exception as exc:
                print(f"  [Price] ERROR: {exc}")

        if not args.skip_financials:
            try:
                collect_financials(ticker, args.output_dir)
            except Exception as exc:
                print(f"  [Financials] ERROR: {exc}")

        if not args.skip_valuation:
            try:
                calculate_valuation(ticker, args.output_dir)
            except Exception as exc:
                print(f"  [Valuation] ERROR: {exc}")

    print(f"\nAll done. Files saved to: {args.output_dir}/")


if __name__ == "__main__":
    main()
