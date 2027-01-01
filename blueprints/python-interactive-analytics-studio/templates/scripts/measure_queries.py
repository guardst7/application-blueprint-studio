"""Measure full-scope cold and warm queries on deterministic SQLite fixtures."""

import importlib
import json
from pathlib import Path
import platform
import statistics
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter
import tracemalloc
import os

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "tests")]
from project_imports import module
app = module("application")
repo = module("infrastructure.sqlite_repository")
domain = module("domain")

results = []
for years in (1, 4):
    with TemporaryDirectory() as directory:
        storage = repo.SQLiteRepository(Path(directory), seed_years=years)
        storage.initialize()
        service = app.AnalyticsService(storage)
        query = domain.Query(filters=domain.FilterState(
            end=domain.START + domain.timedelta(days=365*years-1)
        ))
        measurements = []
        for _ in range(6):
            start = perf_counter()
            snapshot = service.snapshot(query, Event())
            measurements.append((perf_counter() - start) * 1000)
        tracemalloc.start()
        service.snapshot(query, Event())
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        results.append(dict(years=years, rows=len(snapshot.records), downtime=len(snapshot.data.current.downtime),
                            costs=len(snapshot.data.current.costs), cold_ms=round(measurements[0], 1),
                            warm_median_ms=round(statistics.median(measurements[1:]), 1),
                            warm_samples=[round(value, 1) for value in measurements[1:]], python_peak_bytes=peak))
print(json.dumps(dict(platform=platform.platform(), processor=platform.processor(),
                      logical_processors=os.cpu_count(), python=platform.python_version(), results=results), indent=2))
