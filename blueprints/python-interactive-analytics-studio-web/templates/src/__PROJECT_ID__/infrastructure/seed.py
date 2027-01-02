"""Deterministic fictional 2025 operations data with three independent facts."""

from datetime import datetime, time, timedelta, timezone
from math import pi, sin
from random import Random

from ..domain import CURRENCY, START, ZONE, utc_bounds
from . import schema as s

SITES = ("North", "South", "East", "West")
TYPES = ("Press", "Pump", "Conveyor", "Mixer")
REASONS = ("Maintenance", "Setup", "Fault", "Material")
CATEGORIES = ("Energy", "Labor", "Spares", "Services")
SHIFT_HOURS = (6, 7, 7, 8, 9, 9, 9, 10, 11, 12, 13, 14, 14, 14, 15, 17, 18, 19, 20, 21)
SEED_VERSION = "operations-2025-v1"


def seed(connection, *, years: int = 1):
    """Populate synthetic facts and four dimensions. Called within a write transaction."""
    for table, labels in ((s.site, SITES), (s.asset_type, TYPES), (s.reason, REASONS), (s.category, CATEGORIES)):
        connection.execute(table.insert(), [{"code": x, "name": x} for x in labels])
    assets = [
        {"code": f"{site[0]}-{index+1:02d}", "site": site, "kind": TYPES[(site_index + index) % 4],
         "commissioned": START - timedelta(days=60)}
        for site_index, site in enumerate(SITES)
        for index in range(6)
    ]
    connection.execute(s.asset.insert(), assets)
    connection.execute(s.state.insert().values(key="generator", value=SEED_VERSION))
    seed_facts(connection, assets, years=years)


def seed_facts(connection, assets, *, years=1, occupied=frozenset()):
    rng = Random(341209)
    for offset in range(365 * years):
        day = START + timedelta(days=offset)
        daily, downtime, costs = [], [], []
        for index, row in enumerate(assets):
            if (offset * 7 + index * 13) % 173 == 0:
                continue
            code = row["code"]
            scheduled = 480 if day.weekday() < 5 else 240
            loss = max(0, min(scheduled, int(
                scheduled * (0.10 + 0.052 * (index // 6) + 0.08 * sin(offset * pi / 85))
                + rng.randrange(-32, 48)
            )))
            if (offset + index * 17) % 197 == 0:
                loss = scheduled
            target = scheduled * (8 + index % 5) // 12
            output = max(0, (scheduled - loss) * (8 + index % 5) // 10 + rng.randrange(-30, 38))
            if loss == scheduled:
                output = 0
            base = dict(asset=code, day=day)
            if (code, day) not in occupied:
                daily.append(dict(base, scheduled=scheduled, running=scheduled-loss, output=output,
                                  target=target, source="synthetic", batch=None))
            split = [loss] if loss < 75 else [loss // 3, loss - loss // 3]
            for step, minutes in enumerate(split):
                if minutes:
                    hour = SHIFT_HOURS[(index * 3 + offset + step * 5) % len(SHIFT_HOURS)]
                    when = datetime.combine(day, time(hour, 15), ZONE)
                    downtime.append(dict(base, start=when.astimezone(timezone.utc).isoformat(),
                                         minutes=minutes, reason=REASONS[(offset + index + step) % 4]))
            for step in range(1 + ((offset + index) % 3 == 0)):
                when = utc_bounds(day, day)[0] + timedelta(hours=12 + step * 2)
                cents = 1700 + 31 * output + rng.randrange(0, 1500) + (4000 if step else 0)
                costs.append(dict(base, start=when.isoformat(), cents=cents,
                                  category=CATEGORIES[(offset + index + step) % 4], currency=CURRENCY))
        for table, rows in ((s.daily, daily), (s.event, downtime), (s.cost, costs)):
            if rows:
                connection.execute(table.insert(), rows)
