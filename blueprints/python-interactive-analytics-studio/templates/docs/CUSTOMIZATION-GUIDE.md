# Adapt the starter to municipal water demand

This example replaces equipment operations with hourly meter readings. The rendering code stays reusable because its inputs describe axes, units and opaque keys.

1. Define one row per station and UTC hour with delivered liters, rated capacity and quality flag. A station belongs to a district and has a commissioning timestamp. Missing telemetry has no row. Explicit zero liters means zero flow. Rates use liters per hour, and district totals use additive liters. Keep planned capacity in a separate fact when it must cover missing observations.
2. Add migrations for districts, stations and readings in infrastructure. Use a composite station/time primary key and a time index. Start a deterministic repository test with crossings around a local midnight and spring/fall DST changes. Use two stations, a zero observation, a missing hour and multiple maintenance events. Independently aggregate maintenance and readings to avoid duplicated liters.
3. Define immutable `WaterFilter`, `WaterHour` and `WaterSnapshot` domain DTOs with a bounded date range and optional minimum flow in liters. Create a `WaterRepository` port and translate those filters into bound SQLAlchemy Core expressions only in the adapter. Test the service with a fake repository, and the adapter with the real SQLite fixture.
4. Convert grouped hourly results into a generic line chart. Leave unavailable points as `None`. Keys remain station/hour identities understood by the controller.

```python
def demand_plot(hourly):
    points = tuple(
        Datum(hour.local_label, hour.liters, (hour.station_code, hour.utc_start))
        for hour in hourly
    )
    return Plot(Kind.LINE, "Water delivered per hour", "L",
                (Series("Delivered", points),), x_label="Reporting hour")
```

5. Register a developer-owned demand page where `PAGES` defines operations views. Compose a KPI for total liters, the shared line renderer and a table for reading-level drill-through. Map station/time selection into the new controller's filter independently of global dates. Connect the shared calendar to date bounds and an ordered slider to minimum flow. Reuse the background worker and the Operations handling of stale, error and empty states.
6. For a table key, use the immutable station and UTC-hour tuple. On activation, open the corresponding snapshot record and independently retrieved water-quality events. Back restores the user's current filter and sort without reinterpreting the clicked timestamp.
7. Verify district sums, overlapping telemetry and maintenance, empty periods, unit formatting, event selection, pending revision rejection, keyboard actions and two supported palettes. Test on the target desktop and validate migration from the last real stored version.
8. Remove operations-specific pages, imports, seed/reset handlers and ports once the new vertical slice works. Keep generic rendering, Tk controls, scheduling and settings. Replace examples and the generated operational runbook with the new domain's authoritative units, exports and recovery procedure. See [portability](DATABASE-PORTABILITY.md) when moving the adapter to a server.
