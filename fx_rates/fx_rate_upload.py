"""FX rate upload file for a treasury management system.

Fetches daily ECB reference rates (EUR base), converts them to a GBP base,
checks the data and writes a CSV in a simple import layout that a treasury
platform can load (rate date, base currency, quote currency, rate, source).

Checks before the file is written:
  - every required currency is present for every date
  - no rate is zero, negative or missing
  - day-on-day moves above a tolerance are flagged for review (default 3%)

Usage:
    python fx_rate_upload.py --start 2026-11-01 --end 2026-11-30
    python fx_rate_upload.py --sample          # offline test with the sample file

The sample file holds illustrative numbers for testing only, not market data.
"""
import argparse
import io
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
CURRENCIES = ["USD", "JPY", "CHF", "INR", "PLN", "SEK"]  # quote currencies against GBP
ECB_URL = (
    "https://data-api.ecb.europa.eu/service/data/EXR/D.{codes}.EUR.SP00.A"
    "?startPeriod={start}&endPeriod={end}&format=csvdata"
)


def fetch_ecb(start: str, end: str) -> pd.DataFrame:
    import requests  # only needed for live data

    codes = "+".join(["GBP"] + CURRENCIES)
    resp = requests.get(ECB_URL.format(codes=codes, start=start, end=end), timeout=30)
    resp.raise_for_status()
    raw = pd.read_csv(io.StringIO(resp.text))
    return raw[["TIME_PERIOD", "CURRENCY", "OBS_VALUE"]].rename(
        columns={"TIME_PERIOD": "date", "CURRENCY": "ccy", "OBS_VALUE": "eur_rate"})


def load_sample() -> pd.DataFrame:
    return pd.read_csv(HERE / "sample_ecb_rates.csv")


def to_gbp_base(eur_rates: pd.DataFrame) -> pd.DataFrame:
    """ECB quotes units of currency per 1 EUR; GBP-base rate = (CCY per EUR) / (GBP per EUR)."""
    wide = eur_rates.pivot(index="date", columns="ccy", values="eur_rate").sort_index()
    gbp = pd.DataFrame(index=wide.index)
    for ccy in CURRENCIES:
        gbp[ccy] = wide[ccy] / wide["GBP"]
    gbp["EUR"] = 1 / wide["GBP"]
    return gbp


def validate(gbp: pd.DataFrame, tolerance: float) -> pd.DataFrame:
    issues = []
    expected = CURRENCIES + ["EUR"]
    for ccy in expected:
        if ccy not in gbp:
            issues.append({"date": "all", "ccy": ccy, "issue": "currency missing from source"})
            continue
        for date, value in gbp[ccy].items():
            if pd.isna(value):
                issues.append({"date": date, "ccy": ccy, "issue": "rate missing"})
            elif value <= 0:
                issues.append({"date": date, "ccy": ccy, "issue": "rate not positive"})
        moves = gbp[ccy].pct_change().abs()
        for date, move in moves[moves > tolerance].items():
            issues.append({"date": date, "ccy": ccy, "issue": f"day-on-day move {move:.1%} above {tolerance:.0%}"})
    return pd.DataFrame(issues, columns=["date", "ccy", "issue"])


def upload_layout(gbp: pd.DataFrame, source: str) -> pd.DataFrame:
    long = gbp.reset_index().melt(id_vars="date", var_name="QuoteCurrency", value_name="Rate")
    long.insert(1, "BaseCurrency", "GBP")
    long["Rate"] = long["Rate"].round(6)
    long["RateType"] = "Daily reference"
    long["Source"] = source
    return long.rename(columns={"date": "RateDate"}).sort_values(["RateDate", "QuoteCurrency"])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start")
    p.add_argument("--end")
    p.add_argument("--sample", action="store_true", help="use the offline sample file")
    p.add_argument("--tolerance", type=float, default=0.03)
    p.add_argument("--out", default=str(HERE / "output"))
    a = p.parse_args()

    if a.sample:
        raw, source = load_sample(), "Sample (illustrative)"
    elif a.start and a.end:
        raw, source = fetch_ecb(a.start, a.end), "ECB reference rates"
    else:
        p.error("give --start and --end, or --sample")

    gbp = to_gbp_base(raw)
    issues = validate(gbp, a.tolerance)
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    upload = upload_layout(gbp, source)
    upload.to_csv(out / "fx_rate_upload.csv", index=False)
    issues.to_csv(out / "fx_rate_exceptions.csv", index=False)

    print(f"Dates: {gbp.shape[0]} | currencies: {gbp.shape[1]} | upload rows: {len(upload)}")
    if issues.empty:
        print("Checks passed: no missing, non-positive or unusual rates")
    else:
        print(f"{len(issues)} exception(s) to review before upload:")
        print(issues.to_string(index=False))
    print(f"Files written to {out}")
    return 0 if issues.empty else 1


if __name__ == "__main__":
    sys.exit(main())
