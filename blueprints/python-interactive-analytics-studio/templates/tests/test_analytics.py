"""Operations contracts, exact fixtures, independent facts and file safety."""

from dataclasses import replace
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path
import csv
import json
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest

from project_imports import module

app = module("application")
domain = module("domain")
repository = module("infrastructure.sqlite_repository")
schema = module("infrastructure.schema")
operations = module("ui.operations")
visual = module("ui.visual_data")
theme = module("ui.theme")
settings = module("infrastructure.settings")

D, Query = domain.Dimension, domain.Query
SAMPLE = domain.ANCHOR


class DatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.repo = repository.SQLiteRepository(Path(cls.folder.name))
        cls.repo.initialize()
        cls.service = app.AnalyticsService(cls.repo)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def snapshot(self, query=Query()):
        return self.service.snapshot(query, Event())

    def test_seed_coverage_and_independent_totals(self):
        snapshot = self.snapshot()
        self.assertEqual(len(snapshot.data.assets), 24)
        self.assertEqual(snapshot.expected, 8760)
        self.assertEqual(len(snapshot.records), 8709)
        self.assertEqual(len(snapshot.missing_examples), 12)
        self.assertEqual(sum(row.output for row in snapshot.records), snapshot.summary.output)
        self.assertEqual(sum(row.cents for row in snapshot.records), snapshot.summary.cents)
        self.assertEqual(sum(row.downtime for row in snapshot.records), snapshot.summary.downtime)
        self.assertGreater(len(snapshot.data.current.costs), len(snapshot.records))
        self.assertTrue(any(row.output == 0 for row in snapshot.records))
        self.assertIsNone(snapshot.prior.output)

    def test_selection_agrees_across_dashboard_and_export(self):
        query = replace(Query(), selection=operations.selection("North", (D.SITE, "North")))
        snapshot = self.snapshot(query)
        self.assertEqual({r.site for r in snapshot.records}, {"North"})
        self.assertEqual(snapshot.expected, 2190)
        self.assertEqual(sum(r.output for r in snapshot.records), snapshot.summary.output)
        donut = operations.component(visual.Kind.DONUT, snapshot)
        self.assertAlmostEqual(sum(p.value for p in donut.series[0].points), snapshot.summary.cents/100)
        trend = operations.component(visual.Kind.LINE, snapshot)
        self.assertEqual(sum(p.value for p in trend.series[0].points if p.value is not None), snapshot.summary.output)
        table = operations.summary_table(snapshot)
        self.assertEqual(table.rows[-1][-1], snapshot.summary.output)
        self.assertEqual(operations.aggregate_export(snapshot)[-1][1], snapshot.summary)
        self.assertEqual(len(self.snapshot().records), 8709)

    def test_catalog_nonempty_and_missing_scopes(self):
        normal = self.snapshot()
        empty = self.snapshot(Query(filters=domain.FilterState(sites=())))
        self.assertEqual(len(empty.records), 0)
        self.assertIsNone(empty.summary.output)
        for kind in visual.Kind:
            with self.subTest(kind=kind):
                spec = operations.component(kind, normal)
                blank = operations.component(kind, empty)
                if isinstance(spec, visual.Plot):
                    self.assertTrue(any(p.value is not None for series in spec.series for p in series.points))
                    self.assertFalse(any(p.value is not None for series in blank.series for p in series.points))
                else:
                    self.assertTrue(spec.rows)
                    self.assertFalse(blank.rows)
        spark = operations.component(visual.Kind.SPARK, self.snapshot(Query(
            filters=domain.FilterState(sites=("North",), search="n-01")
        )))
        self.assertTrue(any(p.value is None for p in spark.series[0].points))

    def test_calendar_search_sort_and_page(self):
        day = date(2025, 5, 8)
        queries = (
            Query(filters=domain.FilterState(day, day, search="n-02")),
            Query(filters=domain.FilterState(day, day, search="%")),
        )
        match, literal = map(self.snapshot, queries)
        self.assertEqual([(record.asset, record.day) for record in match.records], [("N-02", day)])
        self.assertEqual(literal.records, ())
        ordered = self.snapshot(Query(view=domain.ViewState(sort=domain.Sort.OUTPUT, descending=False, page=1, page_size=10)))
        self.assertEqual(ordered.page, ordered.records[10:20])
        self.assertEqual(list(map(lambda r: r.output, ordered.page)), sorted(r.output for r in ordered.page))

    def test_event_and_range_cohorts(self):
        key = operations.selection("Monday 07", (D.WEEKDAY, 0), (D.HOUR, 7))
        result = self.snapshot(Query(selection=key))
        self.assertGreater(len(result.records), 0)
        self.assertTrue(all(event.local.weekday() == 0 and event.local.hour == 7 for event in result.data.current.downtime))
        self.assertIsNone(result.expected)
        low = self.snapshot(Query(filters=domain.FilterState(utilization=(20, 60))))
        self.assertTrue(low.records)
        self.assertTrue(all(20 <= row.utilization <= 60 for row in low.records))
        self.assertGreater(low.excluded, 0)

    def test_exact_sqlite_fixture_and_utc_boundaries(self):
        with TemporaryDirectory() as folder:
            repo = repository.SQLiteRepository(Path(folder))
            repo.initialize()
            day = date(2025, 11, 2)
            start, stop = domain.utc_bounds(day, day)
            assets = ("N-01", "S-01")
            with repo.transaction(write=True) as connection:
                for table in (schema.daily, schema.event, schema.cost):
                    connection.execute(table.delete().where(table.c.day == day))
                connection.execute(schema.daily.insert(), [
                    dict(asset=assets[0], day=day, scheduled=480, running=360, output=80, target=100, source="fixture"),
                    dict(asset=assets[1], day=day, scheduled=240, running=216, output=120, target=100, source="fixture"),
                ])
                connection.execute(schema.event.insert(), [
                    dict(asset=asset, day=day, start=when.isoformat(), minutes=minutes, reason="Setup")
                    for asset, when, minutes in (
                        (assets[0], start + domain.timedelta(hours=1), 50),
                        (assets[0], start + domain.timedelta(hours=2), 70),
                        (assets[1], start, 24),
                        (assets[1], stop, 999),
                    )
                ])
                connection.execute(schema.cost.insert(), [
                    dict(asset=asset, day=day, start=start.isoformat(), cents=cents, category="Energy", currency="USD")
                    for asset, cents in ((assets[0], 1000), (assets[0], 250), (assets[1], 2750))
                ])
            service = app.AnalyticsService(repo)
            result = service.snapshot(Query(filters=domain.FilterState(day, day)), Event())
            self.assertEqual(result.summary, domain.Totals(200, 200, 144, 4000, 80, 100, 0, Decimal("0.20")))
            midnight_hour = tuple(event.local for event in result.data.current.downtime if event.local.hour == 1)
            self.assertEqual(len(midnight_hour), 2)
            self.assertNotEqual(midnight_hour[0].utcoffset(), midnight_hour[1].utcoffset())
            one = service.snapshot(Query(filters=domain.FilterState(day, day, search="n-01")), Event())
            self.assertEqual(one.summary, domain.Totals(80, 100, 120, 1250, 75, 80, -20, Decimal("0.15625")))

    def test_histogram_waterfall_and_prior(self):
        normal = self.snapshot()
        bins = operations.component(visual.Kind.HISTOGRAM, normal)
        self.assertEqual(sum(p.value for p in bins.series[0].points), len(normal.records))
        mark = next(p for p in bins.series[0].points if p.value)
        self.assertEqual(len(self.snapshot(Query(selection=mark.key)).records), mark.value)
        waterfall = operations.component(visual.Kind.WATERFALL, normal)
        self.assertEqual(waterfall.baseline + sum(p.value for p in waterfall.series[0].points), normal.summary.output)
        one = self.snapshot(Query(filters=domain.FilterState(SAMPLE, SAMPLE)))
        prior = SAMPLE.replace(day=30)
        other = self.snapshot(Query(filters=domain.FilterState(prior, prior)))
        self.assertEqual(one.prior, other.summary)

    def test_import_rollback_reversal_and_export(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            repo = repository.SQLiteRepository(root / "store")
            repo.initialize()
            sample = root / "input.csv"
            header = ",".join(app.CSV_FIELDS)
            valid = f"{header}\nN-01,2026-01-01,480,450,318,344\n"
            sample.write_text(valid + "W-03,2026-01-02,10,99,4,3\n", encoding="utf-8")
            batch = app.preview_csv(sample)
            self.assertEqual(repo.import_days(batch, commit=True).accepted, 0)
            self.assertEqual(sample.read_text(encoding="utf-8"), valid + "W-03,2026-01-02,10,99,4,3\n")
            sample.write_text(valid, encoding="utf-8")
            batch = app.preview_csv(sample)
            self.assertEqual(repo.import_days(batch, commit=False).accepted, 1)
            window = Query(filters=domain.FilterState(date(2026, 1, 1), date(2026, 1, 2)))
            service = app.AnalyticsService(repo)
            self.assertEqual(service.snapshot(window, Event()).records, ())
            self.assertEqual(repo.import_days(batch, commit=True).accepted, 1)
            self.assertEqual(repo.import_days(batch, commit=True).accepted, 0)
            repo.reset_sample()
            result = service.snapshot(window, Event())
            self.assertEqual(result.summary.output, 318)
            self.assertEqual(result.records[0].source, "csv")
            self.assertTrue(result.data.issues)
            path = root / "export.csv"
            sidecar = app.export_csv(path, result, False)
            with path.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(next(csv.DictReader(stream))["output_units"], "318")
            self.assertEqual(json.loads(sidecar.read_text(encoding="utf-8"))["snapshot_count"], 1)
            grouped = root / "totals.csv"
            app.export_csv(grouped, result, True, operations.aggregate_export(result))
            with grouped.open(encoding="utf-8", newline="") as stream:
                totals = list(csv.DictReader(stream))
            self.assertEqual(totals[-1]["output_units"], "318")
            with self.assertRaises(FileExistsError):
                app.export_csv(path, result, False)
            self.assertEqual(repo.undo_import(), 1)
            self.assertEqual(service.snapshot(window, Event()).records, ())

    def test_foreign_keys_backup_and_migration_recovery(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            repo = repository.SQLiteRepository(root)
            repo.initialize()
            with self.assertRaises(Exception):
                with repo.transaction(write=True) as connection:
                    connection.execute(schema.asset.insert().values(code="bad", site="bad", kind="bad", commissioned=SAMPLE))
            with repo.transaction(write=True) as connection:
                connection.execute(schema.ledger.delete().where(schema.ledger.c.version == 2))
                for step in schema.MIGRATIONS[1]:
                    connection.exec_driver_sql(f"DROP INDEX {step.element.name}")
            repo.initialize()
            backups = tuple(root.glob("operations-before-v2-*.db"))
            self.assertEqual(len(backups), 1)
            with closing(sqlite3.connect(backups[0])) as connection:
                self.assertEqual(connection.execute("SELECT max(version) FROM schema_version").fetchone(), (1,))
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(len(app.AnalyticsService(repo).snapshot(Query(), Event()).records), 8709)
            with repo.transaction(write=True) as connection:
                connection.execute(schema.ledger.update().where(schema.ledger.c.version == 1).values(checksum="wrong"))
            with self.assertRaisesRegex(RuntimeError, "migration history"):
                repo.initialize()
            missing = repository.SQLiteRepository(root / "missing")
            missing.marker.touch()
            with self.assertRaisesRegex(RuntimeError, "missing"):
                missing.initialize()


class DomainTests(unittest.TestCase):
    def test_exact_independent_fact_fixture_and_fake_repository(self):
        day = SAMPLE
        a, b = domain.Asset("A", "North", "Press", day), domain.Asset("B", "South", "Pump", day)
        stamp = domain.utc_bounds(day, day)[0]
        fixture = domain.Scope((a, b), (
            domain.Day("A", day, 480, 360, 80, 100),
            domain.Day("B", day, 240, 216, 120, 100),
        ), (
            domain.Downtime("A", stamp, day, 50, "Setup"),
            domain.Downtime("A", stamp, day, 70, "Fault"),
            domain.Downtime("B", stamp, day, 24, "Material"),
        ), (
            domain.Cost("A", stamp, day, 1000, "Labor"),
            domain.Cost("A", stamp, day, 250, "Energy"),
            domain.Cost("B", stamp, day, 2750, "Spares"),
        ))

        class Fake:
            def read(self, query, _):
                scope = fixture
                if query.filters.search == "A":
                    scope = domain.Scope((a,), tuple(row for row in fixture.days if row.asset == "A"),
                                         tuple(row for row in fixture.downtime if row.asset == "A"),
                                         tuple(row for row in fixture.costs if row.asset == "A"))
                return domain.Read(scope, domain.Scope((), (), (), ()), (a, b), (), (), 0)

        service = app.AnalyticsService(Fake())
        result = service.snapshot(Query(filters=domain.FilterState(day, day)), Event())
        self.assertEqual(result.summary, domain.Totals(200, 200, 144, 4000, 80, 100, 0, Decimal("0.20")))
        self.assertEqual({r.asset: r.cents for r in result.records}, {"A": 1250, "B": 2750})
        one = service.snapshot(Query(filters=domain.FilterState(day, day, search="A")), Event())
        self.assertEqual(one.summary, domain.Totals(80, 100, 120, 1250, 75, 80, -20, Decimal("0.15625")))

    def test_utc_dst_bucketing_and_zero(self):
        cases = ((date(2025, 3, 9), 23), (date(2025, 11, 2), 25))
        for day, length in cases:
            start, stop = domain.utc_bounds(day, day)
            self.assertEqual((stop-start).total_seconds(), length*3600)
        day = date(2025, 11, 2)
        start, _ = domain.utc_bounds(day, day)
        first = (start + domain.timedelta(hours=1)).astimezone(domain.ZONE)
        second = (start + domain.timedelta(hours=2)).astimezone(domain.ZONE)
        self.assertEqual((first.hour, second.hour), (1, 1))
        self.assertNotEqual(first.utcoffset(), second.utcoffset())
        self.assertEqual(domain.Grain.WEEK.period(day)[0], date(2025, 10, 27))
        self.assertEqual(domain.Grain.MONTH.period(day)[1], date(2025, 11, 30))
        result = domain.totals(domain.Scope((), (domain.Day("A", day, 0, 0, 0, 0),), (), ()))
        self.assertEqual(result.output, 0)
        self.assertIsNone(result.cost_per_unit)
        self.assertIsNone(result.utilization)
        self.assertEqual(domain.difference(40, 0), (40, None))
        self.assertEqual(domain.pearson(((1, 2), (2, 4), (3, 6))), 1.0)
        self.assertIsNone(domain.pearson(((1, 2), (1, 4))))
        self.assertEqual(app.safe_cell(" \t=2+2"), "' \t=2+2")
        self.assertEqual(app.safe_cell(-42), -42)

    def test_worker_rejects_stale_and_accepts_current_failure(self):
        worker = app.QueryWorker()
        self.addCleanup(worker.close)
        started, release = Event(), Event()
        def old(cancel):
            started.set()
            release.wait(3)
            self.assertTrue(cancel.is_set())
            return "old"
        worker.submit(old)
        self.assertTrue(started.wait(2))
        worker.submit(lambda _: "obsolete")
        worker.submit(lambda _: "new")
        release.set()
        deadline = monotonic() + 3
        result = None
        while monotonic() < deadline and result is None:
            sleep(.01)
            result = worker.receive()
        self.assertEqual(result, ("new", None))
        worker.submit(lambda _: 1/0)
        worker.future.result(timeout=2)
        self.assertIsInstance(worker.receive()[1], ZeroDivisionError)

    def test_palette_and_settings_fallback(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "palette-bundle.json"
            colors = theme.DEFAULT
            path.write_text(json.dumps({"default": "first", "palettes": [
                {"id": "first", "tokens": {"name": "First", "colors": colors}},
                {"id": "second", "tokens": {"name": "Second", "colors": colors}},
            ]}), encoding="utf-8")
            palette = theme.Palettes(path)
            self.assertEqual(palette.resolve("second"), "second")
            self.assertEqual(palette.resolve("absent"), "first")
            store = settings.Settings(root)
            store.save(palette="second", scale=1.15)
            store.save(geometry="1024x716")
            self.assertEqual(settings.Settings(root).values["scale"], 1.15)


if __name__ == "__main__":
    unittest.main()
