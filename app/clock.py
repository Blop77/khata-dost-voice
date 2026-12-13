"""The shop's clock. Servers usually run on UTC; a kirana's day, "this month" and reminder hours are Indian time.
Set SHOP_TZ to change the zone. Times are stored with their offset (e.g. +05:30) so every browser shows them right."""
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

SHOP_TZ = ZoneInfo(os.getenv("SHOP_TZ", "Asia/Kolkata"))


def now() -> datetime:
    return datetime.now(SHOP_TZ)


def today() -> date:
    return now().date()
