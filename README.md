# rule605-bucket-check

Put order records into the amended SEC Rule 605 speed buckets and size bins, and get each monthly report's due date, offline.

[![Checks](https://github.com/bde-labs/rule605-bucket-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/rule605-bucket-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/rule605-bucket-check rule605-bucket-check classify orders.csv

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/rule605-bucket-check
rule605-bucket-check classify orders.csv

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/rule605-bucket-check.git && cd rule605-bucket-check
python3 -B -m rule605_bucket_check classify samples/orders.csv
python3 -B -m rule605_bucket_check due --month 2026-11
bash check
```

Output of `python3 -B -m rule605_bucket_check due --month 2026-11` (exit code 0):

```text
report_month: 2026-11
due_date: 2026-12-31
amended_rule: yes
best_displayed_price: yes
```

An offline calculator that puts invented orders into the amended SEC Rule 605 speed buckets and size bins and gives report due dates and phase-in flags. It is not legal or compliance advice.

This tool has two commands. `classify` reads a CSV of made-up order records (when each order arrived, when it became executable if known, when it filled, and its dollar size) and says which of the rule's eight speed buckets and eight size bins each order falls into. `due` gives the due date of a monthly report and says whether the amended rule, and the newer best-displayed-price columns, apply to that month. It uses only the Python standard library, calls no network, writes no file, gives no trading or investment advice and calls no prices. The sample orders are invented: invented ids, sizes and times, no real firm, venue, customer, symbol-level data or published report.

This is not legal or compliance advice and not an implementation of the SEC's detailed-file layout (55 fields) or its summary-report CSV schema; neither was readable when this was written, so neither is modeled.

## Use

    python3 -B -m rule605_bucket_check classify FILE
    python3 -B -m rule605_bucket_check classify -
    python3 -B -m rule605_bucket_check due --month 2026-11
    bash check

`classify` reads UTF-8 CSV (`-` is standard input, at most 1,000,000 bytes) with the header columns `order_id,order_type,notional_usd,receipt_ts,executable_ts,executed_ts` (extra columns are ignored); `executable_ts` may be empty. `notional_usd` is a plain decimal string read with `decimal.Decimal`. Timestamps are ISO 8601 UTC with `Z`: `YYYY-MM-DDTHH:MM:SS` plus at most six fractional digits (more are rejected, not rounded). Output is one line per order, in file order: `ORDER_ID: bucket=b1..b8 size=s1..s8 combined=yes|no delay_us=N`. `due` prints `report_month`, `due_date`, `amended_rule` and `best_displayed_price`.

Exit 0 on success, 2 for a usage problem or bad input. Bad input prints one line `error: line N: reason` per problem to standard error, in file order, with nothing on standard output; every row is checked (no row is skipped after an error), but no order line is printed when any row has an error. Row problems: a missing column (line 1), an empty, over-long, non-ASCII or duplicate `order_id`, a `notional_usd` that is not a decimal string or is negative, a timestamp that does not match the format or is not a real date and time, more than six fractional digits, a wrong number of fields, or a negative delay (`executed_ts` before its start time). File problems print `error: classify: reason` (cannot read, empty, over 1,000,000 bytes, not UTF-8). A bad `--month` prints `error: --month: reason`.

## Rules

- Timing bucket: the delay is `executed_ts` minus `executable_ts` when that is present, else minus `receipt_ts`, in whole microseconds with integer arithmetic. Lower bound inclusive, upper bound exclusive: `b1` under 100 microseconds; `b2` 100 microseconds to under 1 millisecond; `b3` 1 ms to under 10 ms; `b4` 10 ms to under 1 second; `b5` 1 s to under 10 s; `b6` 10 s to under 30 s; `b7` 30 s to under 5 minutes; `b8` 5 minutes or more. The tool does not decide from `order_type` whether the order was executable at receipt; the caller supplies `executable_ts` when the rule's "becomes executable" clock applies.
- Size bin (summary-report table, lower bound inclusive): `s1` under $250; `s2` $250 to under $1,000; `s3` $1,000 to under $5,000; `s4` $5,000 to under $10,000; `s5` $10,000 to under $20,000; `s6` $20,000 to under $50,000; `s7` $50,000 to under $200,000; `s8` $200,000 or more. `combined=yes` for `s1` to `s7` and `no` for `s8`, because "all order sizes combined" excludes orders of $200,000 or more.
- Due date and phase: the due date is the last calendar day of the month after the report month (the SEC staff FAQ says November 2026 reports are due by the end of December 2026). `amended_rule` is `yes` from `2026-08` on (compliance date 2026-08-01, SEC release 34-104147) and `no` before; no obligation before August is stated. `best_displayed_price` is `yes` from `2026-11` on and `no` before (staff FAQ, staff views, not binding). Months run from 0001-01 to 9998-12.

The rule text is 17 CFR 242.605 (a)(1)(i)(G) to (N) for the buckets and (a)(2) for the bins, as read from the eCFR on 2026-11-27.

## Open facts and out of scope

Open: which order types use the receipt clock and which the "becomes executable" clock is not decided here; how "four calendar months later" for a broker-dealer's first reporting period is counted is not modeled; whether the eight bucket counts must sum to the shares executed is not checked; the S&P 500 section split needs an index list and is not modeled. Out of scope: realized or effective spread math, price improvement against the best displayed price, building a report file, the customer-account threshold, the exemption orders.

## Contributing

Bug reports and rule corrections are welcome. Open an issue at https://github.com/bde-labs/rule605-bucket-check/issues, or start a
thread at https://github.com/bde-labs/rule605-bucket-check/discussions. Run `bash check` before you send a change; it must exit 0.
