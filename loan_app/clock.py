"""Business dates follow the cooperative's Philippine timezone on every host."""
from datetime import datetime
from zoneinfo import ZoneInfo

MANILA = ZoneInfo('Asia/Manila')


def today():
    return datetime.now(MANILA).date()
