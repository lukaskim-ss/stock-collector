import json
import time
from pathlib import Path

import pandas as pd
import requests

CACHE_DIR = Path(".cache")
HEADERS = {
    "User-Agent": "stock-collector research@example.com",
    "Accept-Encoding": "gzip, deflate",
}

# Candidates listed in priority order; first match found wins
SUMMARY_CONCEPT_MAP = {
    "revenue": [
        "Revenues",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "SalesRevenueNet",
        "SalesRevenueGoodsNet",
    ],
    "cost_of_revenue": [
        "CostOfRevenue",
        "CostOfGoodsAndServicesSold",
        "CostOfGoodsSold",
    ],
    "gross_profit": ["GrossProfit"],
    "research_and_development": ["ResearchAndDevelopmentExpense"],
    "selling_general_administrative": [
        "SellingGeneralAndAdministrativeExpense",
        "GeneralAndAdministrativeExpense",
    ],
    "operating_income": ["OperatingIncomeLoss"],
    "interest_expense": [
        "InterestExpense",
        "InterestAndDebtExpense",
    ],
    "income_before_tax": [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    ],
    "income_tax": [
        "IncomeTaxExpenseBenefit",
    ],
    "net_income": [
        "NetIncomeLoss",
        "ProfitLoss",
        "NetIncomeLossAvailableToCommonStockholdersBasic",
    ],
    "eps_basic": ["EarningsPerShareBasic"],
    "eps_diluted": ["EarningsPerShareDiluted"],
    "shares_basic": ["WeightedAverageNumberOfSharesOutstandingBasic"],
    "shares_diluted": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
    "total_assets": ["Assets"],
    "current_assets": ["AssetsCurrent"],
    "cash_and_equivalents": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsAndShortTermInvestments",
        "CashAndCashEquivalentsAndShortTermInvestments",
    ],
    "total_liabilities": ["Liabilities"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "long_term_debt": [
        "LongTermDebt",
        "LongTermDebtNoncurrent",
        "LongTermNotesPayable",
    ],
    "stockholders_equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "retained_earnings": ["RetainedEarningsAccumulatedDeficit"],
    "shares_outstanding": ["CommonStockSharesOutstanding"],
    "operating_cashflow": ["NetCashProvidedByUsedInOperatingActivities"],
    "investing_cashflow": ["NetCashProvidedByUsedInInvestingActivities"],
    "financing_cashflow": ["NetCashProvidedByUsedInFinancingActivities"],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PaymentsForCapitalImprovements",
        "AcquisitionsNetOfCashAcquiredAndPurchasesOfBusinesses",
    ],
    "depreciation_amortization": [
        "DepreciationDepletionAndAmortization",
        "Depreciation",
    ],
    "dividends_paid": [
        "PaymentsOfDividends",
        "PaymentsOfDividendsCommonStock",
    ],
}


def _ensure_cache_dir() -> None:
    CACHE_DIR.mkdir(exist_ok=True)


def get_cik(ticker: str) -> str:
    _ensure_cache_dir()
    cache_file = CACHE_DIR / "company_tickers.json"

    if not cache_file.exists():
        resp = requests.get(
            "https://www.sec.gov/files/company_tickers.json",
            headers=HEADERS,
            timeout=30,
        )
        resp.raise_for_status()
        cache_file.write_text(resp.text, encoding="utf-8")

    data = json.loads(cache_file.read_text(encoding="utf-8"))
    mapping = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in data.values()}

    ticker_upper = ticker.upper()
    if ticker_upper not in mapping:
        raise ValueError(f"Ticker '{ticker}' not found in SEC EDGAR")
    return mapping[ticker_upper]


def get_company_facts(cik: str) -> dict:
    _ensure_cache_dir()
    cache_file = CACHE_DIR / f"facts_{cik}.json"

    if not cache_file.exists():
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        resp = requests.get(url, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        cache_file.write_text(resp.text, encoding="utf-8")
        time.sleep(0.1)

    return json.loads(cache_file.read_text(encoding="utf-8"))


def build_financial_df(facts: dict, form_type: str) -> pd.DataFrame:
    us_gaap = facts.get("facts", {}).get("us-gaap", {})
    # Fiscal period tags to exclude based on form type
    quarterly_fps = {"Q1", "Q2", "Q3"}
    annual_fps = {"FY", "CY"}

    all_records: dict[str, dict] = {}

    for concept_name, concept_data in us_gaap.items():
        units = concept_data.get("units", {})

        # Process USD first so it takes precedence over other units
        unit_order = sorted(units.keys(), key=lambda u: 0 if u == "USD" else 1)
        seen_dates_for_concept: set[str] = set()

        for unit_type in unit_order:
            entries = units[unit_type]

            if form_type == "10-K":
                filtered = [
                    e for e in entries
                    if e.get("form") == "10-K" and e.get("fp") not in quarterly_fps
                ]
            else:
                filtered = [
                    e for e in entries
                    if e.get("form") == "10-Q" and e.get("fp") not in annual_fps
                ]

            if not filtered:
                continue

            # Deduplicate by end_date: keep latest-filed entry (handles amendments)
            by_end_date: dict[str, dict] = {}
            for entry in filtered:
                end = entry.get("end")
                if not end:
                    continue
                filed = entry.get("filed", "")
                if end not in by_end_date or filed > by_end_date[end].get("filed", ""):
                    by_end_date[end] = entry

            for end_date, entry in by_end_date.items():
                if end_date in seen_dates_for_concept:
                    continue
                if end_date not in all_records:
                    all_records[end_date] = {"end_date": end_date}
                if concept_name not in all_records[end_date]:
                    all_records[end_date][concept_name] = entry["val"]
                    seen_dates_for_concept.add(end_date)

    if not all_records:
        return pd.DataFrame()

    df = pd.DataFrame(list(all_records.values()))
    df = df.sort_values("end_date").reset_index(drop=True)
    return df


def build_summary_df(full_df: pd.DataFrame) -> pd.DataFrame:
    if full_df.empty:
        return pd.DataFrame()

    summary = pd.DataFrame()
    summary["end_date"] = full_df["end_date"]
    summary.insert(1, "fiscal_year", pd.to_datetime(summary["end_date"]).dt.year)

    for summary_name, concepts in SUMMARY_CONCEPT_MAP.items():
        matched = None
        for concept in concepts:
            if concept in full_df.columns:
                matched = full_df[concept].values
                break
        summary[summary_name] = matched

    # Derive free cash flow
    if "operating_cashflow" in summary.columns and "capex" in summary.columns:
        ocf = pd.to_numeric(summary["operating_cashflow"], errors="coerce")
        capex = pd.to_numeric(summary["capex"], errors="coerce").abs()
        fcf = ocf - capex
        summary["free_cashflow"] = fcf.where(ocf.notna(), other=pd.NA)

    return summary
