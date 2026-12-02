"""Provider (Xtream Codes) login, against a stand-in server on this machine."""

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from core.iptv_manager import IPTVManager
from core.xtream import XtreamError, fetch_live_channels, normalize_server

USER, PASSWORD = "test user", "p@ss/word"  # made up for this test


class FakeProvider(BaseHTTPRequestHandler):
    def do_GET(self):
        query = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
        ok = query.get("username") == USER and query.get("password") == PASSWORD
        action = query.get("action")
        if not ok:
            body = {"user_info": {"auth": 0}}
        elif action == "get_live_categories":
            body = [{"category_id": "7", "category_name": "News"}]
        elif action == "get_live_streams":
            body = [
                {"stream_id": 11, "name": "One", "category_id": "7"},
                {"stream_id": "12", "name": "Two", "category_id": "99"},
                {"stream_id": "../x", "name": "Bad id"},
            ]
        else:
            body = {"user_info": {"auth": 1, "status": "Active"}}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *args):
        pass


class TestXtream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeProvider)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.address = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_server_addresses(self):
        self.assertEqual(normalize_server("host:80/"), "http://host:80")
        self.assertEqual(normalize_server("https://h/get.php?username=a"), "https://h")
        for bad in ("ftp://h", "http://", "http://u:p@h"):
            with self.assertRaises(XtreamError, msg=bad):
                normalize_server(bad)

    def test_channels(self):
        channels = fetch_live_channels(self.address, USER, PASSWORD)
        self.assertEqual([c.name for c in channels], ["One", "Two"])
        self.assertEqual([c.group for c in channels], ["News", "General"])
        self.assertEqual(channels[0].url, f"{self.address}/live/test%20user/p%40ss%2Fword/11.ts")
        manager = IPTVManager()
        self.assertEqual(manager.add_channels(channels), 2)
        self.assertEqual(manager.add_channels(channels), 0)  # signing in twice adds nothing

    def test_errors_do_not_reveal_the_password(self):
        for server, password in ((self.address, "wrong-secret"), ("http://127.0.0.1:1", "wrong-secret")):
            with self.assertRaises(XtreamError) as caught:
                fetch_live_channels(server, USER, password, timeout=5)
            self.assertNotIn("wrong-secret", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
