"""接続アダプターの確認。外部には接続しない（localhost の偽APIだけ）。"""
import importlib, json, os, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

PKG = os.environ.get("LEAPER_PKG", "leaper_os")
mod = lambda n: importlib.import_module(f"{PKG}.{n}")
M, factory, manual = mod("models"), mod("factory"), mod("providers.manual")
KEY = "sk-TEST-SECRET"
SEEN = []


class Fake(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append((self.path, dict(self.headers)))
        mode = body["model"]
        if mode in ("500", "redirect"):
            self.send_response(500 if mode == "500" else 302)
            self.send_header("Location", "/stolen")
            self.end_headers()
            return
        text = "回答\n異議: 止めたい" if mode == "object" else "回答"
        if self.path.endswith("/messages"):
            data = {"content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}
        else:
            data = {"choices": [{"message": {"content": text},
                                 "finish_reason": "length" if mode == "cut" else "stop"}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def log_message(self, *a):
        pass


class Adapters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_with(self, service="openai", model="ok", **intent):
        item = {"service": service, "model": model, "base_url": self.url, "key_env": "T_KEY"}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"T_KEY": KEY}):
            path = Path(d) / "c.json"
            path.write_text(json.dumps({r: item for r in ("structure", "logic", "safety")}))
            return factory.create_conductor(path).run(M.Intent(goal="下書き", **intent))

    def test_both_api_shapes(self):
        for service in ("openai", "claude"):
            with self.subTest(service):
                self.assertEqual(self.run_with(service).status, M.RunStatus.COMPLETED)

    def test_objection_pauses(self):
        self.assertEqual(self.run_with(model="object").status, M.RunStatus.PENDING_HUMAN_APPROVAL)

    def test_failures_stop_without_leaking_key(self):
        for model in ("500", "cut", "redirect"):
            with self.subTest(model):
                SEEN.clear()
                result = self.run_with(model=model)
                self.assertEqual(result.status, M.RunStatus.FAILED)
                self.assertNotIn(KEY, str(result.governance.reasons))
                self.assertEqual(len(SEEN), 1)

    def test_plain_http_to_outside_is_refused(self):
        with self.assertRaises(ValueError):
            mod("providers.http").post_json("http://example.com/v1", {}, {}, 1)

    def test_manual_relay(self):
        profile = M.ModelProfile("m", "manual", frozenset({M.Role.LOGIC}), {}, 1, 1, frozenset(M.DataClassification))
        lines = iter(["案です", "**異議:** 危険\x1b[2K", "END"])
        task = M.Task("logic", M.Role.LOGIC, "指示", "依頼")
        result = manual.ManualProvider(profile, lambda: next(lines), lambda _: None).run(task, {})
        self.assertEqual(result.objection, "危険[2K")


if __name__ == "__main__":
    unittest.main()
