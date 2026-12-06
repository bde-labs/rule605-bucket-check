"""Fixed values from 17 CFR 242.605 (a)(1)(i)(G) to (N) and (a)(2), and the dates from SEC release 34-104147 and the staff FAQ."""
from decimal import Decimal
from typing import List, Tuple

MAX_BYTES = 1000000
COLUMNS = ("order_id", "order_type", "notional_usd", "receipt_ts", "executable_ts", "executed_ts")
MAX_ID_LENGTH = 40
# Speed buckets, lower bound inclusive and upper bound exclusive, in whole microseconds. b8 has no upper bound.
BUCKET_LIMITS: List[int] = [100, 1000, 10000, 1000000, 10000000, 30000000, 300000000]
# Size bins in US dollars, lower bound inclusive. s8 ($200,000 or more) is left out of "all order sizes combined".
SIZE_LIMITS: List[Decimal] = [Decimal(n) for n in (250, 1000, 5000, 10000, 20000, 50000, 200000)]
# The amended rule applies to report months from 2026-08 (compliance date 2026-08-01); best displayed price from 2026-11.
AMENDED_FROM: Tuple[int, int] = (2026, 8)
BEST_DISPLAYED_PRICE_FROM: Tuple[int, int] = (2026, 11)
NOTE_USAGE = "error: expected classify FILE or due --month YYYY-MM"
