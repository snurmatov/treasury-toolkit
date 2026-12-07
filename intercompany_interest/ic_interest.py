"""Intercompany loan interest schedule.

Reads the loan register and base rates from intercompany_interest_calculator.xlsx,
calculates monthly interest for every active loan, and checks that interest
receivable and payable net to zero for the group in each currency.

Usage:
    python ic_interest.py                     # full year 2026
    python ic_interest.py --month 2026-11     # one month only

Synthetic data for a fictional group; no real company figures.
"""
import argparse
import calendar
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
WORKBOOK = HERE / "intercompany_interest_calculator.xlsx"
DAY_COUNT = {"GBP": 365, "EUR": 360, "USD": 360}  # money-market convention


def load_inputs(path: Path):
    loans = pd.read_excel(path, sheet_name="Loans", header=3).dropna(subset=["Loan ID"])
    rates = pd.read_excel(path, sheet_name="Rates", header=3, usecols="A:D", nrows=12).dropna(subset=["Month"])
    rates["Month"] = pd.to_datetime(rates["Month"]).dt.to_period("M")
    loans["Start date"] = pd.to_datetime(loans["Start date"])
    loans["Maturity"] = pd.to_datetime(loans["Maturity"])
    return loans, rates.set_index("Month")


def monthly_schedule(loans: pd.DataFrame, rates: pd.DataFrame, months) -> pd.DataFrame:
    rows = []
    for month in months:
        month_start = month.to_timestamp()
        days = calendar.monthrange(month.year, month.month)[1]
        for _, loan in loans.iterrows():
            if not (loan["Start date"] <= month_start <= loan["Maturity"]):
                continue
            base = rates.loc[month, loan["Base rate"]]
            all_in = base + loan["Margin"]
            basis = DAY_COUNT[loan["Currency"]]
            interest = round(loan["Principal"] * all_in * days / basis, 2)
            rows.append({
                "Month": str(month), "Loan ID": loan["Loan ID"], "Lender": loan["Lender"],
                "Borrower": loan["Borrower"], "Currency": loan["Currency"],
                "Principal": loan["Principal"], "Base rate": base, "Margin": loan["Margin"],
                "All-in rate": round(all_in, 6), "Days": days, "Basis": basis, "Interest": interest,
            })
    return pd.DataFrame(rows)


def entity_summary(schedule: pd.DataFrame) -> pd.DataFrame:
    receivable = schedule.groupby(["Month", "Lender", "Currency"])["Interest"].sum().rename("Receivable")
    payable = schedule.groupby(["Month", "Borrower", "Currency"])["Interest"].sum().rename("Payable")
    receivable.index.names = payable.index.names = ["Month", "Entity", "Currency"]
    summary = pd.concat([receivable, payable], axis=1).fillna(0.0)
    summary["Net"] = summary["Receivable"] - summary["Payable"]
    return summary.reset_index()


def group_check(summary: pd.DataFrame) -> pd.DataFrame:
    check = summary.groupby(["Month", "Currency"])["Net"].sum().round(2).rename("Group net").reset_index()
    check["Status"] = check["Group net"].abs().lt(0.01).map({True: "Balanced", False: "Out of balance"})
    return check


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--month", help="single month as YYYY-MM (default: all of 2026)")
    parser.add_argument("--out", default=str(HERE / "output"), help="folder for the CSV files")
    args = parser.parse_args()

    loans, rates = load_inputs(WORKBOOK)
    months = [pd.Period(args.month, "M")] if args.month else list(rates.index)
    schedule = monthly_schedule(loans, rates, months)
    summary = entity_summary(schedule)
    check = group_check(summary)

    out = Path(args.out)
    out.mkdir(exist_ok=True)
    schedule.to_csv(out / "ic_interest_schedule.csv", index=False)
    summary.to_csv(out / "ic_interest_by_entity.csv", index=False)
    check.to_csv(out / "ic_group_check.csv", index=False)

    print(f"Loans: {len(loans)} | months: {len(months)} | interest rows: {len(schedule)}")
    print(schedule.groupby("Currency")["Interest"].sum().round(2).to_string())
    failed = check[check["Status"] != "Balanced"]
    print("Group check: all currencies balanced" if failed.empty else f"Group check FAILED:\n{failed}")
    print(f"CSV files written to {out}")


if __name__ == "__main__":
    main()
