# Treasury Toolkit

Small, working tools for the monthly routine of a group treasury team: intercompany loan interest, FX rate uploads, bank account and mandate control, and bank charge checks. I built them to show how I would handle these tasks in a multi-entity group that runs a treasury management system such as Kyriba.

All data is synthetic and belongs to a fictional group ("Example Group"). No real company, account or market figures are used.

## What is inside

| Folder | Tool | What it does |
|---|---|---|
| `intercompany_interest/` | `intercompany_interest_calculator.xlsx` | Loan register, monthly base rates and a month selector. Calculates interest for each intercompany loan (actual/365 for GBP, actual/360 for EUR and USD), compares it with what each borrower booked, and checks that receivable and payable net to zero for the group in each currency. |
| `intercompany_interest/` | `ic_interest.py` | The same calculation in Python for a full year, with CSV outputs for the schedule, the entity summary and the group check. |
| `fx_rates/` | `fx_rate_upload.py` | Pulls ECB daily reference rates, converts them to a GBP base, checks for missing, non-positive or unusual moves, and writes an import file for a treasury system plus an exceptions file. |
| `bank_mandates/` | `bank_account_mandate_register.xlsx` | Bank master data, authorised signatories, an e-banking access review and a bank charges check against tariff. |

## The controls each tool applies

- **Intercompany interest:** loans outside their start and maturity dates are excluded; a booked figure that differs by more than 1 unit is flagged "Check"; the group must balance by currency before month-end close.
- **FX rates:** every required currency must be present for every date; zero or negative rates stop the upload; day-on-day moves above 3% (adjustable) go to an exceptions file for review. The sample data contains one deliberate PLN spike, so the check fires on the way up and on the way back.
- **Bank mandates:** open accounts with fewer than two active signatories are flagged.
- **Access review:** a user who can both create and approve payments for the same entity is a segregation-of-duties conflict; leavers who still have access are flagged for same-day removal.
- **Bank charges:** fees are compared with transactions x tariff plus the monthly fee; variances above the tolerance are queried with the bank, and accounts marked "To close" that only generate fees are listed for closure (bank rationalisation).

## How to run

```bash
pip install -r requirements.txt

# Intercompany interest for 2026, or a single month
python intercompany_interest/ic_interest.py
python intercompany_interest/ic_interest.py --month 2026-11

# FX rate upload: live ECB data, or the offline sample
python fx_rates/fx_rate_upload.py --start 2026-11-01 --end 2026-11-30
python fx_rates/fx_rate_upload.py --sample
```

The Excel workbooks need no set-up. Blue text marks inputs, black text marks formulas, green text marks links to other sheets, and yellow cells are settings you can change.

## Notes

- Base rates in the workbook are illustrative placeholders, not market data. In practice they would come from the Bank of England (SONIA), the ECB (€STR) and the New York Fed (SOFR).
- The FX import layout (rate date, base currency, quote currency, rate, rate type, source) is a simple generic format. A real treasury system would map these columns to its own template.

## Author

Shukurullo Nurmatov, MSc Finance and Investment, Durham University.
[LinkedIn](https://www.linkedin.com/in/nurmatov-shukurullo)
