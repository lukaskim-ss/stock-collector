from pathlib import Path

from utils.edgar_utils import (
    build_financial_df,
    build_summary_df,
    get_cik,
    get_company_facts,
)


def collect_financials(ticker: str, output_dir: str = "output") -> None:
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)

    print(f"  [Financials] Fetching SEC EDGAR data for {ticker}...")

    cik = get_cik(ticker)
    facts = get_company_facts(cik)
    entity_name = facts.get("entityName", ticker)
    print(f"  [Financials] Entity: {entity_name}  (CIK: {cik})")

    for form_type, suffix in [("10-K", "10k"), ("10-Q", "10q")]:
        print(f"  [Financials] Building {form_type} dataset...")

        full_df = build_financial_df(facts, form_type)

        if full_df.empty:
            print(f"  [Financials] No {form_type} data found")
            continue

        # Full (all XBRL concepts)
        full_path = output_path / f"{ticker}_financials_{suffix}_full.csv"
        full_df.to_csv(full_path, index=False)
        print(
            f"  [Financials] {len(full_df)} rows × {len(full_df.columns)} cols → {full_path}"
        )

        # Summary (key metrics with standard column names)
        summary_df = build_summary_df(full_df)
        if not summary_df.empty:
            summary_path = output_path / f"{ticker}_financials_{suffix}_summary.csv"
            summary_df.to_csv(summary_path, index=False)
            print(f"  [Financials] Summary ({len(summary_df)} rows) → {summary_path}")
