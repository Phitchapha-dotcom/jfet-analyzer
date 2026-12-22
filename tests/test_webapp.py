import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.fet_engine import CASES
from src.webapp import create_server


class TestWebApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, method, path, body=None, headers=None):
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        req = Request(self.base + path, data=data, method=method)
        if body is not None:
            req.add_header("Content-Type", "application/json")
        for key, value in (headers or {}).items():
            req.add_header(key, value)
        try:
            with urlopen(req, timeout=5) as resp:
                raw = resp.read()
                return resp.status, dict(resp.headers), raw
        except HTTPError as exc:
            raw = exc.read()
            return exc.code, dict(exc.headers), raw

    def get_json(self, path):
        status, headers, raw = self.request("GET", path)
        return status, headers, json.loads(raw.decode("utf-8"))

    def post_json(self, path, payload):
        status, headers, raw = self.request("POST", path, payload)
        return status, headers, json.loads(raw.decode("utf-8"))

    def test_health_endpoint(self):
        status, headers, data = self.get_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["ok"], True)
        self.assertIn("application/json", headers.get("Content-Type", ""))
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_cases_endpoint_returns_all_presets_and_metadata(self):
        status, _, data = self.get_json("/api/cases")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(len(data["cases"]), 9)
        self.assertEqual(data["cases"][0]["id"], "EE01")
        self.assertEqual(data["cases"][-1]["id"], "EE09")
        self.assertEqual(set(data["devices"]), {"jfet", "dmosfet", "emosfet"})
        self.assertEqual(set(data["biases"]), {"fixed", "self", "divider", "feedback"})

    def test_static_assets_are_served(self):
        expectations = {
            "/": ("text/html", "FET Bias"),
            "/index.html": ("text/html", "app.js"),
            "/styles.css": ("text/css", "--"),
            "/app.js": ("application/javascript", "renderSchematic"),
            "/charts.js": ("application/javascript", "FetCharts"),
            "/schematic.js": ("application/javascript", "FetSchematic"),
            "/favicon.svg": ("image/svg+xml", "<svg"),
        }
        for path, (content_type, marker) in expectations.items():
            with self.subTest(path=path):
                status, headers, raw = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(content_type, headers.get("Content-Type", ""))
                text = raw.decode("utf-8")
                if path == "/app.js":
                    self.assertIn("FetSchematic", text)
                else:
                    self.assertIn(marker, text)

    def test_head_request_has_no_body(self):
        status, headers, raw = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertEqual(raw, b"")
        self.assertGreater(int(headers.get("Content-Length", "0")), 0)

    def test_index_uses_circuit_selection_without_ee_case_grid(self):
        _, _, raw = self.request("GET", "/")
        html = raw.decode("utf-8")
        self.assertIn("Circuit selection", html)
        self.assertIn("Parameters", html)
        self.assertIn('id="calculate-btn"', html)
        self.assertIn("Calculate Q-point", html)
        self.assertNotIn("case-grid", html)
        self.assertNotIn("case-chip", html)
        self.assertNotIn("EE01", html)
        self.assertNotIn("EE02", html)
        _, _, js = self.request("GET", "/app.js")
        script = js.decode("utf-8")
        self.assertNotIn("renderCaseGrid", script)
        self.assertNotIn("case_id", script)
        self.assertNotIn("preset", script.lower())

    def test_analyze_all_nine_cases_via_api(self):
        for case_id, case in CASES.items():
            with self.subTest(case=case_id):
                status, _, data = self.post_json("/api/analyze", {
                    "device": case["device"],
                    "bias": case["bias"],
                    "params": case["params"],
                })
                self.assertEqual(status, 200)
                self.assertTrue(data["ok"])
                self.assertEqual(data["case_id"], case_id)
                self.assertEqual(data["status"], "SATURATION")
                self.assertIsNotNone(data["qpoint"])

    def test_analyze_ee02_live_change(self):
        status, _, data = self.post_json("/api/analyze", {
            "device": "jfet",
            "bias": "self",
            "params": dict(CASES["EE02"]["params"], rs=0.5),
        })
        self.assertEqual(status, 200)
        q = data["qpoint"]
        self.assertAlmostEqual(q["idq_ma"], 3.05572809, places=5)
        self.assertAlmostEqual(q["vgsq_v"], -1.52786405, places=5)
        self.assertAlmostEqual(q["vdsq_v"], 7.36067977, places=5)

    def test_analyze_returns_warning_cutoff_and_model_limit_as_200(self):
        cases = [
            ("jfet", "self", dict(CASES["EE02"]["params"], vdd=6.0), "WARNING"),
            ("emosfet", "fixed", dict(CASES["EE07"]["params"], vg=1.5), "CUTOFF"),
            ("jfet", "fixed", dict(CASES["EE01"]["params"], vg=1.0), "MODEL_LIMIT"),
        ]
        for device, bias, params, expected in cases:
            with self.subTest(expected=expected):
                status, _, data = self.post_json("/api/analyze", {
                    "device": device, "bias": bias, "params": params,
                })
                self.assertEqual(status, 200)
                self.assertTrue(data["ok"])
                self.assertEqual(data["status"], expected)
                if expected == "MODEL_LIMIT":
                    self.assertIsNone(data["qpoint"])
                else:
                    self.assertIsNotNone(data["qpoint"])

    def test_invalid_inputs_return_400_with_error(self):
        payloads = [
            ("bad vp", {"device": "jfet", "bias": "self", "params": dict(CASES["EE02"]["params"], vp=4.0)}),
            ("missing param", {"device": "jfet", "bias": "self", "params": {"vdd": 15.0}}),
            ("unsupported", {"device": "jfet", "bias": "feedback", "params": CASES["EE02"]["params"]}),
            ("nonzero rs", {"device": "jfet", "bias": "fixed", "params": dict(CASES["EE01"]["params"], rs=1.0)}),
            ("bad rs type", {"device": "jfet", "bias": "fixed", "params": dict(CASES["EE01"]["params"], rs="x")}),
        ]
        for label, payload in payloads:
            with self.subTest(label=label):
                status, _, data = self.post_json("/api/analyze", payload)
                self.assertEqual(status, 400)
                self.assertEqual(data["ok"], False)
                self.assertIsInstance(data["error"], str)
                self.assertTrue(data["error"])

    def test_malformed_requests_are_rejected(self):
        requests = [
            ("empty body", b"", 400),
            ("invalid json", b"{not json", 400),
            ("json array", b"[]", 400),
            ("missing device", json.dumps({"bias": "self", "params": {}}).encode(), 400),
            ("bad params type", json.dumps({"device": "jfet", "bias": "self", "params": []}).encode(), 400),
        ]
        for label, raw, expected_status in requests:
            with self.subTest(label=label):
                status, _, body = self.request("POST", "/api/analyze", raw)
                self.assertEqual(status, expected_status)
                data = json.loads(body.decode("utf-8"))
                self.assertFalse(data["ok"])
                self.assertTrue(data["error"])

    def test_oversized_body_returns_413(self):
        raw = b"{" + b" " * 100_001 + b"}"
        status, _, body = self.request("POST", "/api/analyze", raw)
        self.assertEqual(status, 413)
        data = json.loads(body.decode("utf-8"))
        self.assertFalse(data["ok"])

    def test_unknown_routes_return_404(self):
        for method, path in (("GET", "/nope"), ("POST", "/api/nope")):
            with self.subTest(method=method, path=path):
                status, _, raw = self.request(method, path, {} if method == "POST" else None)
                self.assertEqual(status, 404)
                data = json.loads(raw.decode("utf-8"))
                self.assertFalse(data["ok"])

    def test_response_headers_include_nosniff_and_cache_control(self):
        status, headers, _ = self.request("GET", "/app.js")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("Cache-Control"), "no-store")


if __name__ == "__main__":
    unittest.main()
