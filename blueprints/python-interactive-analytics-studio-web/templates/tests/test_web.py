"""Exercise the generated Flask routes and real SQLite transactions."""

from importlib import import_module
from io import BytesIO
import csv
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from flask import url_for
from project import PACKAGE, ROOT

config = import_module(f"{PACKAGE}.config")
web = import_module(f"{PACKAGE}.web")
domain = import_module(f"{PACKAGE}.domain")
query = import_module(f"{PACKAGE}.query")
catalog = import_module(f"{PACKAGE}.visuals.visual_data")
routes = import_module(f"{PACKAGE}.routes")
theme = import_module(f"{PACKAGE}.theme")


class ApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.settings = config.Settings.load(data_dir=Path(cls.folder.name))
        cls.app = web.create_app(cls.settings, log_to_disk=False)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def setUp(self):
        self.client = self.app.test_client()

    def token(self):
        page = self.client.get("/workspace/settings").data
        return re.search(rb'name="csrf" value="([^"]+)"', page)[1].decode()

    def preview(self, content):
        return self.client.post("/import/preview", data={
            "csrf": self.token(), "csv": (BytesIO(content), "daily.csv")
        })

    def test_workspaces_and_catalog(self):
        for page in routes.PAGES:
            with self.subTest(page=page):
                response = self.client.get(f"/workspace/{page}")
                self.assertEqual(response.status_code, 200)
                self.assertIn(f"<h1>{routes.PAGES[page]}</h1>".encode(), response.data)
                if page == "overview":
                    self.assertIn(b'8,709', response.data)
        for kind in catalog.Kind:
            with self.subTest(component=kind):
                response = self.client.get("/workspace/gallery", query_string={"component": kind})
                self.assertEqual(response.status_code, 200)
                if kind not in {catalog.Kind.KPI, catalog.Kind.RECORDS, catalog.Kind.SUMMARY}:
                    self.assertIn(f'data-chart-kind="{kind}"'.encode(), response.data)

    def test_filters_selection_export_and_drillthrough(self):
        pick = query.pick_value(domain.Selection("North", ((domain.Dimension.SITE, "North"),)))
        params = {"pick": pick, "start": "2025-12-01", "end": "2025-12-31", "search": "N",
                  "size": "10", "sort": "Output", "order": "asc", "p": "2"}
        page = self.client.get("/workspace/records", query_string=params)
        self.assertIn(b"Page 2 of", page.data)
        bundle = self.client.get("/export/records", query_string=params)
        self.assertEqual(bundle.status_code, 200)
        with ZipFile(BytesIO(bundle.data)) as archive:
            rows = list(csv.DictReader(archive.read("records.csv").decode().splitlines()))
            context = json.loads(archive.read("context.json"))
        self.assertGreater(len(rows), 15)
        self.assertEqual(len(rows), context["snapshot_count"])
        self.assertEqual({row["site_code"] for row in rows}, {"North"})
        self.assertEqual([int(row["output_units"]) for row in rows], sorted(int(row["output_units"]) for row in rows))
        row = rows[12]
        with self.app.test_request_context():
            url = url_for("studio.record", asset=row["asset_code"], day=row["business_date"], **params)
        detail = self.client.get(url)
        self.assertEqual(detail.status_code, 200)
        self.assertIn(b"Downtime events", detail.data)
        self.assertIn(b"Cost events", detail.data)
        self.assertIn(b"p=2", detail.data)

    def test_summary_and_invalid_scopes(self):
        response = self.client.get("/export/summary")
        with ZipFile(BytesIO(response.data)) as archive:
            rows = list(csv.DictReader(archive.read("summary.csv").decode().splitlines()))
        self.assertEqual(rows[-1]["group_code"], "Grand total")
        self.assertEqual(sum(int(item["output_units"]) for item in rows[:-1]), int(rows[-1]["output_units"]))
        for params in ({"start": "2026-01-01", "end": "2025-01-01"}, {"low": "101"},
                       {"pick": '["x",{"Minimum output":"4"},null]'}, {"bins": "not an integer"}):
            self.assertEqual(self.client.get("/", query_string=params).status_code, 400)
        response = self.client.get("/", query_string={"search": "absent fixture"})
        self.assertIn(b'id="record-count">0', response.data)
        self.assertIn(b"No rows match this scope", response.data)

    def test_import_conflict_restart_and_undo(self):
        upload = (ROOT / "examples" / "daily-import.csv").read_bytes()
        self.assertIn(b"issues before importing", self.preview(b"bogus").data)
        a, b = (self.preview(upload) for _ in range(2))
        capture = rb'name="preview" value="([^"]+)"'
        tokens = [re.search(capture, response.data)[1].decode() for response in (a, b)]
        csrf = self.token()
        second_client = self.app.test_client()
        second_client.get("/workspace/settings")
        with second_client.session_transaction() as state:
            second_csrf = state["csrf"]
        denied = second_client.post("/import/commit", data={"csrf": second_csrf, "preview": tokens[0]},
                                    follow_redirects=True)
        self.assertIn(b"preview is unavailable", denied.data)
        self.assertIn(b"Imported", self.client.post("/import/commit", data={
            "csrf": csrf, "preview": tokens[0]}, follow_redirects=True).data)
        self.assertIn(b"dataset changed", self.client.post("/import/commit", data={
            "csrf": csrf, "preview": tokens[1]}, follow_redirects=True).data)
        restarted = web.create_app(self.settings, log_to_disk=False).test_client()
        quality = restarted.get("/workspace/quality").data
        self.assertIn(b"Imported", quality)
        self.assertIn(b"Rejected", quality)
        self.assertIn(b"occupied-key", quality)
        self.assertEqual(self.client.post("/dataset/reset", data={"csrf": csrf, "confirm": "yes"}).status_code, 303)
        self.assertIn(b"Imported", restarted.get("/workspace/quality").data)
        self.assertEqual(self.client.post("/dataset/undo", data={"csrf": csrf, "confirm": "yes"}).status_code, 303)
        self.assertIn(b"Reversed", restarted.get("/workspace/quality").data)

    def test_chart_colors_for_custom_surfaces(self):
        for surface in ("#192521", "#FFF9F4", "#777777", "#707070"):
            choices = theme._chart_colors({"surface": surface, "chart1": surface, "chart2": "#123658"})
            self.assertEqual(len(set(choices)), 5)
            self.assertTrue(all(theme._contrast(color, surface) >= 3 for color in choices))

    def test_http_defaults(self):
        response = self.client.get("/")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.client.get("/", headers={"Host": "example.invalid"}).status_code, 400)
        self.assertEqual(self.client.post("/dataset/reset", data={"confirm": "yes"}).status_code, 400)
        self.assertEqual(self.client.post("/dataset/reset", data={"csrf": self.token()}).status_code, 400)
        with self.assertRaises(ValueError):
            config.Settings.load(host="0.0.0.0")
