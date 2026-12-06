import csv
import datetime
import io
from decimal import Decimal
from typing import List, Optional, Tuple

from .rules import COLUMNS, MAX_BYTES, MAX_ID_LENGTH

DIGITS = "0123456789"


class InputError(Exception):
    pass


class Order:
    def __init__(self, order_id: str, notional: Decimal, delay_us: int) -> None:
        self.order_id = order_id
        self.notional = notional
        self.delay_us = delay_us


def is_digits(text: str) -> bool:
    return text != "" and all(ch in DIGITS for ch in text)


def parse_notional(text: str) -> Decimal:
    """A plain decimal string such as 1234.50; a leading minus is reported as negative."""
    body = text[1:] if text.startswith("-") else text
    whole, dot, frac = body.partition(".")
    if not is_digits(whole) or (dot != "" and not is_digits(frac)) or len(body) > 30:
        raise ValueError("notional_usd is not a decimal string")
    if text.startswith("-"):
        raise ValueError("notional_usd is negative")
    return Decimal(body)


def parse_ts(text: str, name: str) -> int:
    """ISO 8601 UTC with Z, whole seconds plus at most six fractional digits; returns whole microseconds."""
    if not text.endswith("Z"):
        raise ValueError("%s does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z" % name)
    main, dot, frac = text[:-1].partition(".")
    if dot != "" and not is_digits(frac):
        raise ValueError("%s does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z" % name)
    if len(main) != 19 or main[4] != "-" or main[7] != "-" or main[10] != "T" or main[13] != ":" or main[16] != ":":
        raise ValueError("%s does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z" % name)
    parts = (main[:4], main[5:7], main[8:10], main[11:13], main[14:16], main[17:])
    if not all(is_digits(p) for p in parts):
        raise ValueError("%s does not match YYYY-MM-DDTHH:MM:SS[.ffffff]Z" % name)
    if len(frac) > 6:
        raise ValueError("%s has more than six fractional digits" % name)
    year, month, day, hour, minute, second = (int(p) for p in parts)
    if hour > 23 or minute > 59 or second > 59:
        raise ValueError("%s is not a valid time" % name)
    try:
        ordinal = datetime.date(year, month, day).toordinal()
    except ValueError:
        raise ValueError("%s is not a valid date" % name)
    seconds = ordinal * 86400 + hour * 3600 + minute * 60 + second
    return seconds * 1000000 + (int(frac.ljust(6, "0")) if frac else 0)


def read_rows(data: bytes) -> List[Tuple[int, List[str]]]:
    if len(data) > MAX_BYTES:
        raise InputError("the file is larger than 1,000,000 bytes")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("the file is not UTF-8")
    if text.strip() == "":
        raise InputError("the file is empty")
    reader = csv.reader(io.StringIO(text, newline=""))
    rows: List[Tuple[int, List[str]]] = []
    try:
        for record in reader:
            rows.append((reader.line_num, record))
    except csv.Error:
        raise InputError("line %d: the CSV text is malformed" % (reader.line_num,))
    return rows


def parse_orders(data: bytes) -> Tuple[List[Order], List[str]]:
    """Return the orders and every row error, in file order. No row is skipped after an error."""
    rows = read_rows(data)
    errors: List[str] = []
    header = rows[0][1]
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        return [], ["line %d: missing column %s" % (rows[0][0], ", ".join(missing))]
    index = {name: header.index(name) for name in COLUMNS}
    orders: List[Order] = []
    seen = set()
    for line, record in rows[1:]:
        if len(record) != len(header):
            errors.append("line %d: the row has %d fields but the header has %d" % (line, len(record), len(header)))
            continue
        problems: List[str] = []
        order_id = record[index["order_id"]]
        if order_id == "":
            problems.append("order_id is empty")
        elif len(order_id) > MAX_ID_LENGTH or not all(33 <= ord(ch) < 127 for ch in order_id):
            problems.append("order_id must be at most 40 printable ASCII characters without spaces")
        elif order_id in seen:
            problems.append("order_id is a duplicate")
        seen.add(order_id)
        notional: Optional[Decimal] = None
        try:
            notional = parse_notional(record[index["notional_usd"]])
        except ValueError as exc:
            problems.append(str(exc))
        stamps = {}
        for name in ("receipt_ts", "executable_ts", "executed_ts"):
            value = record[index[name]]
            if name == "executable_ts" and value == "":
                continue
            try:
                stamps[name] = parse_ts(value, name)
            except ValueError as exc:
                problems.append(str(exc))
        if not problems:
            start_name = "executable_ts" if "executable_ts" in stamps else "receipt_ts"
            delay = stamps["executed_ts"] - stamps[start_name]
            if delay < 0:
                problems.append("executed_ts is before " + start_name)
            elif notional is not None:
                orders.append(Order(order_id, notional, delay))
        errors.extend("line %d: %s" % (line, p) for p in problems)
    return orders, errors
