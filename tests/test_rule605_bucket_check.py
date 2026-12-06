import contextlib
import io
import os
import sys
import unittest
from decimal import Decimal
from typing import List, Optional

from rule605_bucket_check.checks import classify_line, due_lines, parse_month, size_bin, timing_bucket
from rule605_bucket_check.cli import main
from rule605_bucket_check.model import InputError, parse_notional, parse_orders, parse_ts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER = "order_id,order_type,notional_usd,receipt_ts,executable_ts,executed_ts"
T0 = "2026-11-02T14:30:00Z"


def run(args: List[str], stdin: Optional[str] = None) -> List[object]:
    out, err = io.StringIO(), io.StringIO()
    saved = sys.stdin
    if stdin is not None:
        sys.stdin = io.TextIOWrapper(io.BytesIO(stdin.encode("utf-8")), encoding="utf-8")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(args)
    finally:
        sys.stdin = saved
    return [code, out.getvalue(), err.getvalue()]


def csv_text(*rows: str) -> str:
    return chr(10).join((HEADER,) + rows) + chr(10)


def one(notional: str, receipt: str, executable: str, executed: str, order_id: str = "o1") -> List[object]:
    return run(["classify", "-"], csv_text(",".join([order_id, "limit", notional, receipt, executable, executed])))


def errors_of(*rows: str) -> List[str]:
    return parse_orders(csv_text(*rows).encode("utf-8"))[1]


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


def sample_text(name: str) -> str:
    with open(sample(name), encoding="utf-8") as fh:
        return fh.read()


class Rule605BucketCheckTest(unittest.TestCase):
    def test_timing_bucket_boundaries(self) -> None:
        edges = [(99, "b1"), (100, "b2"), (999, "b2"), (1000, "b3"), (9999, "b3"), (10000, "b4"), (999999, "b4"), (1000000, "b5"),
                 (9999999, "b5"), (10000000, "b6"), (29999999, "b6"), (30000000, "b7"), (299999999, "b7"), (300000000, "b8")]
        for delay, bucket in edges:
            with self.subTest(delay=delay):
                self.assertEqual(timing_bucket(delay), bucket)
        self.assertEqual((timing_bucket(0), timing_bucket(10 ** 12)), ("b1", "b8"))

    def test_delay_uses_executable_ts_else_receipt(self) -> None:
        self.assertEqual(one("100", T0, "", "2026-11-02T14:30:01.5Z"), [0, "o1: bucket=b5 size=s1 combined=yes delay_us=1500000" + chr(10), ""])
        executable = one("100", T0, "2026-11-02T14:30:01Z", "2026-11-02T14:30:01.5Z")
        self.assertEqual(executable, [0, "o1: bucket=b4 size=s1 combined=yes delay_us=500000" + chr(10), ""])
        self.assertEqual(parse_ts("2026-11-02T14:30:00.000001Z", "t") - parse_ts(T0, "t"), 1)
        self.assertEqual(parse_ts("2026-11-02T14:30:00.5Z", "t") - parse_ts(T0, "t"), 500000)
        self.assertEqual(parse_ts("2027-01-01T00:00:00Z", "t") - parse_ts("2026-12-31T23:59:59.999999Z", "t"), 1)
        self.assertEqual(one("100", T0, "", T0)[1], "o1: bucket=b1 size=s1 combined=yes delay_us=0" + chr(10))

    def test_size_bin_boundaries_and_combined(self) -> None:
        edges = [("249.99", "s1"), ("250.00", "s2"), ("999.99", "s2"), ("1000", "s3"), ("4999.99", "s3"), ("5000", "s4"), ("9999.99", "s4"),
                 ("10000", "s5"), ("19999.99", "s5"), ("20000", "s6"), ("49999.99", "s6"), ("50000", "s7"), ("199999.99", "s7"),
                 ("200000.00", "s8"), ("200000.01", "s8"), ("0", "s1")]
        for text, size in edges:
            with self.subTest(notional=text):
                self.assertEqual(size_bin(parse_notional(text)), size)
        order = parse_orders(csv_text("a,limit,199999.99," + T0 + ",," + T0).encode("utf-8"))[0][0]
        self.assertTrue(classify_line(order).endswith("size=s7 combined=yes delay_us=0"))
        order = parse_orders(csv_text("a,limit,200000.00," + T0 + ",," + T0).encode("utf-8"))[0][0]
        self.assertTrue(classify_line(order).endswith("size=s8 combined=no delay_us=0"))
        self.assertEqual(size_bin(Decimal("1E+3")), "s3")

    def test_due_dates_and_phases(self) -> None:
        cases = [
            ("2026-07", "2026-08-31", "no", "no"),
            ("2026-08", "2026-09-30", "yes", "no"),
            ("2026-10", "2026-11-30", "yes", "no"),
            ("2026-11", "2026-12-31", "yes", "yes"),
            ("2026-12", "2027-01-31", "yes", "yes"),
            ("2028-01", "2028-02-29", "yes", "yes"),
        ]
        for month, due, amended, best in cases:
            with self.subTest(month=month):
                want = "report_month: %s" % month + chr(10) + "due_date: %s" % due + chr(10) + "amended_rule: %s" % amended + chr(10) + "best_displayed_price: %s" % best + chr(10)
                self.assertEqual(run(["due", "--month", month]), [0, want, ""])
        self.assertEqual(due_lines(*parse_month("0001-01"))[1], "due_date: 0001-02-28")
        for bad in ("2026-13", "2026-00", "2026-1", "26-11", "2026/11", "2026-11-01", "", "abcd-ef", "9999-12", "0000-05"):
            with self.subTest(bad=bad):
                self.assertEqual(run(["due", "--month", bad])[0:2], [2, ""])
        self.assertEqual(run(["due", "--month", "2026-13"])[2], "error: --month: the month must be from 0001-01 to 9998-12" + chr(10))
        self.assertEqual(run(["due", "--month", "x"])[2], "error: --month: the month must look like YYYY-MM" + chr(10))

    def test_input_errors_in_rows(self) -> None:
        ok = T0 + ",,2026-11-02T14:30:01Z"
        self.assertEqual(errors_of("a,limit,1," + ok), [])
        self.assertEqual(errors_of(",limit,1," + ok), ["line 2: order_id is empty"])
        self.assertEqual(errors_of("a,limit,1," + ok, "a,limit,1," + ok), ["line 3: order_id is a duplicate"])
        self.assertEqual(errors_of("a b,limit,1," + ok), ["line 2: order_id must be at most 40 printable ASCII characters without spaces"])
        for text in ("abc", "1e3", "1.", ".5", " 1", "NaN", "1,5", "+1", "1_0", ""):
            with self.subTest(notional=text):
                self.assertEqual(errors_of('a,limit,"%s",%s' % (text, ok)), ["line 2: notional_usd is not a decimal string"])
        self.assertEqual(errors_of("a,limit,-0.01," + ok), ["line 2: notional_usd is negative"])
        self.assertEqual(errors_of("a,limit,1,2026-11-02 14:30:00," + ",2026-11-02T14:30:01Z"), ["line 2: receipt_ts does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z"])
        self.assertEqual(errors_of("a,limit,1," + T0 + ",,2026-11-02T14:30:01+00:00"), ["line 2: executed_ts does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z"])
        self.assertEqual(errors_of("a,limit,1," + T0 + ",,2026-11-02T14:30:00.1234567Z"), ["line 2: executed_ts has more than six fractional digits"])
        self.assertEqual(errors_of("a,limit,1," + T0 + ",,2026-02-30T14:30:00Z"), ["line 2: executed_ts is not a valid date"])
        self.assertEqual(errors_of("a,limit,1," + T0 + ",,2026-11-02T24:00:00Z"), ["line 2: executed_ts is not a valid time"])
        self.assertEqual(errors_of("a,limit,1," + T0 + ",,"), ["line 2: executed_ts does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z"])
        self.assertEqual(errors_of("a,limit,1,2026-11-02T14:30:05Z,,2026-11-02T14:30:01Z"), ["line 2: executed_ts is before receipt_ts"])
        self.assertEqual(errors_of("a,limit,1," + T0 + ",2026-11-02T14:30:05Z,2026-11-02T14:30:01Z"), ["line 2: executed_ts is before executable_ts"])
        self.assertEqual(errors_of("a,limit,1"), ["line 2: the row has 3 fields but the header has 6"])
        many = errors_of(",limit,-1,x,,y", "b,limit,1," + ok, "b,limit,1," + ok)
        self.assertEqual(len(many), 5)
        self.assertEqual(many[0], "line 2: order_id is empty")
        self.assertEqual(many[-1], "line 4: order_id is a duplicate")
        orders, errs = parse_orders(csv_text("a,limit,1," + ok, "bad,limit,x," + ok, "c,limit,2," + ok).encode("utf-8"))
        self.assertEqual(([o.order_id for o in orders], len(errs)), (["a", "c"], 1))

    def test_file_and_usage_errors(self) -> None:
        self.assertEqual(run(["classify", "-"], chr(10).join(["order_id,order_type,notional_usd"]) + chr(10)), [2, "", "error: line 1: missing column receipt_ts, executable_ts, executed_ts" + chr(10)])
        self.assertEqual(run(["classify", "-"], HEADER + chr(10)), [0, "", ""])
        self.assertEqual(run(["classify", "-"], ""), [2, "", "error: classify: the file is empty" + chr(10)])
        self.assertEqual(run(["classify", sample("missing.csv")]), [2, "", "error: classify: cannot read input" + chr(10)])
        self.assertEqual(run(["classify", "-"], "x" * 1000001), [2, "", "error: classify: the file is larger than 1,000,000 bytes" + chr(10)])
        self.assertEqual(run(["classify", "-"], HEADER + chr(10) + chr(10))[0], 2)
        with self.assertRaises(InputError):
            parse_orders(bytes([255, 254]))
        extra = HEADER + ",note" + chr(10) + "a,limit,5," + T0 + ",," + T0 + ",hello" + chr(10)
        self.assertEqual(run(["classify", "-"], extra), [0, "a: bucket=b1 size=s1 combined=yes delay_us=0" + chr(10), ""])
        usage = "error: expected classify FILE or due --month YYYY-MM" + chr(10)
        for args in ([], ["classify"], ["classify", ""], ["classify", "--x"], ["classify", "a", "b"], ["due"], ["due", "2026-11"], ["due", "--month"], ["bogus"]):
            with self.subTest(args=args):
                self.assertEqual(run(args), [2, "", usage])

    def test_samples_and_output(self) -> None:
        code, out, err = run(["classify", sample("orders.csv")])
        self.assertEqual((code, err), (0, ""))
        lines = out.split(chr(10))
        self.assertEqual(len(lines), 17)
        self.assertEqual(lines[0], "ord-100: bucket=b1 size=s1 combined=yes delay_us=0")
        self.assertEqual(lines[14], "ord-114: bucket=b8 size=s8 combined=no delay_us=300000000")
        self.assertEqual(lines[15], "ord-120: bucket=b4 size=s4 combined=yes delay_us=500000")
        self.assertEqual([x.split()[1] for x in lines[:15]], ["bucket=b1", "bucket=b1", "bucket=b2", "bucket=b2", "bucket=b3", "bucket=b3", "bucket=b4", "bucket=b4", "bucket=b5", "bucket=b5", "bucket=b6", "bucket=b6", "bucket=b7", "bucket=b7", "bucket=b8"])
        code, out, err = run(["classify", sample("bad_orders.csv")])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err.count(chr(10)), 8)
        self.assertTrue(err.startswith("error: line 3: order_id is empty" + chr(10) + "error: line 4: order_id is a duplicate" + chr(10)))
        self.assertTrue(all(32 <= ord(ch) < 127 for ch in (out + err).replace(chr(10), "")))
        self.assertEqual(run(["classify", "-"], sample_text("orders.csv"))[1], run(["classify", sample("orders.csv")])[1])


if __name__ == "__main__":
    unittest.main()
