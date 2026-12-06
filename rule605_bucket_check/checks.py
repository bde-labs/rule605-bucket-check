import calendar
import datetime
from decimal import Decimal
from typing import List, Tuple

from .model import Order
from .rules import AMENDED_FROM, BEST_DISPLAYED_PRICE_FROM, BUCKET_LIMITS, SIZE_LIMITS


def timing_bucket(delay_us: int) -> str:
    for number, limit in enumerate(BUCKET_LIMITS, 1):
        if delay_us < limit:
            return "b%d" % number
    return "b%d" % (len(BUCKET_LIMITS) + 1)


def size_bin(notional: Decimal) -> str:
    for number, limit in enumerate(SIZE_LIMITS, 1):
        if notional < limit:
            return "s%d" % number
    return "s%d" % (len(SIZE_LIMITS) + 1)


def classify_line(order: Order) -> str:
    size = size_bin(order.notional)
    combined = "yes" if size != "s%d" % (len(SIZE_LIMITS) + 1) else "no"
    return "%s: bucket=%s size=%s combined=%s delay_us=%d" % (order.order_id, timing_bucket(order.delay_us), size, combined, order.delay_us)


def parse_month(text: str) -> Tuple[int, int]:
    digits = text[:4] + text[5:]
    if len(text) != 7 or text[4] != "-" or not digits.isascii() or not digits.isdigit():
        raise ValueError("the month must look like YYYY-MM")
    year, month = int(text[:4]), int(text[5:])
    if month < 1 or month > 12 or year < 1 or year > 9998:
        raise ValueError("the month must be from 0001-01 to 9998-12")
    return year, month


def due_lines(year: int, month: int) -> List[str]:
    """The due date is the last calendar day of the month after the report month."""
    due_year, due_month = (year + 1, 1) if month == 12 else (year, month + 1)
    due = datetime.date(due_year, due_month, calendar.monthrange(due_year, due_month)[1])
    amended = "yes" if (year, month) >= AMENDED_FROM else "no"
    best = "yes" if (year, month) >= BEST_DISPLAYED_PRICE_FROM else "no"
    return [
        "report_month: %04d-%02d" % (year, month),
        "due_date: %s" % due.isoformat(),
        "amended_rule: " + amended,
        "best_displayed_price: " + best,
    ]
