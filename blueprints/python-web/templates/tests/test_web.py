"""Exercise Flask request handling and a real loopback Waitress listener."""

from html import unescape
from importlib import import_module
from pathlib import Path
import socket
import re
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import ProxyHandler, build_opener
import unittest

from waitress import create_server

from project import PACKAGE

config = import_module(f"{PACKAGE}.config")
web = import_module(f"{PACKAGE}.web")


class HttpTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.settings = config.Settings.load(data_dir=Path(temp.name))
        self.app = web.create_app(self.settings, log_to_disk=False)
        self.client = self.app.test_client()

    def token(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return re.search(r'name="csrf" value="([^"]+)"', response.get_data(as_text=True))[1]

    def test_form_crud_and_restart(self):
        token = self.token("/records/new")
        invalid = self.client.post("/records/new", data={"title": " ", "csrf": token})
        self.assertEqual(invalid.status_code, 422)
        self.assertIn(b'id="title-error"', invalid.data)
        created = self.client.post("/records/new", data={"title": "<record>", "notes": "First note", "csrf": token})
        self.assertEqual(created.status_code, 303)
        location = created.location
        self.assertIn(b"&lt;record&gt;", self.client.get(location).data)
        edit = location + "/edit"
        changed = self.client.post(edit, data={"csrf": self.token(edit), "title": "Changed", "notes": "Revised"})
        self.assertEqual(changed.status_code, 303)

        restarted = web.create_app(self.settings, log_to_disk=False)
        self.assertEqual(restarted.secret_key, self.app.secret_key)
        self.client = restarted.test_client()
        self.assertIn(b"Revised", self.client.get(location).data)
        delete = location + "/delete"
        token = self.token(delete)
        self.assertEqual(self.client.get(location).status_code, 200)
        self.assertEqual(self.client.post(delete, data={"csrf": token}).status_code, 303)
        self.assertEqual(self.client.get(location).status_code, 404)

    def test_request_protections(self):
        page = self.client.get("/")
        self.assertIn(config.NAME, unescape(page.get_data(as_text=True)))
        self.assertIn("frame-ancestors 'none'", page.headers["Content-Security-Policy"])
        self.assertEqual(page.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(page.headers["Cache-Control"], "no-store")
        self.assertFalse(self.app.debug)
        token = self.token("/records/new")
        cookie = self.client.get_cookie(self.app.config["SESSION_COOKIE_NAME"])
        self.assertTrue(cookie.http_only)
        self.assertEqual(cookie.same_site, "Strict")
        self.assertEqual(self.client.post("/records/new", data={"title": "No token"}).status_code, 400)
        self.assertEqual(self.client.post("/records/new", data={"title": "Invalid", "csrf": "é"}).status_code, 400)
        self.assertEqual(self.app.test_client().post("/records/new", data={"title": "Cross-session", "csrf": token}).status_code, 400)
        response = self.client.get("/", headers={"Host": "untrusted.invalid"})
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(b"untrusted.invalid", response.data)
        self.assertEqual(self.client.post("/records/new", data={"csrf": token, "notes": "x" * 70_000}).status_code, 413)

    def test_waitress_serves_page_and_reports_port_conflict(self):
        server = create_server(self.app, host="127.0.0.1", port=0, map={}, asyncore_loop_timeout=0.1)
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            port = int(server.effective_port)
            opener = build_opener(ProxyHandler({}))
            with opener.open(f"http://127.0.0.1:{port}/", timeout=5) as response:
                self.assertIn("waitress", response.headers["Server"].lower())
                self.assertIn(b"No records yet", response.read())
        finally:
            server.close()
            server.task_dispatcher.shutdown()
            thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        # A Windows Waitress listener enables SO_REUSEADDR. Claim an exclusive
        # listener so the second half tests a genuine, portable bind conflict.
        with socket.socket() as occupied:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                occupied.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            occupied.bind(("127.0.0.1", 0))
            occupied.listen()
            with self.assertRaises(OSError):
                create_server(self.app, host="127.0.0.1", port=occupied.getsockname()[1])
