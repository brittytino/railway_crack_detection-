"""Tests for the website server. Run with: python -m pytest tests/test_web.py"""

import json
import sys
from pathlib import Path

import tornado.testing

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from web.server import SAMPLES, make_app  # noqa: E402

class ServerTest(tornado.testing.AsyncHTTPTestCase):
    def get_app(self):
        return make_app()

    def upload(self, name, body):
        payload = (b'--x\r\nContent-Disposition: form-data; name="file"; filename="' + name.encode() +
                   b'"\r\nContent-Type: application/octet-stream\r\n\r\n' + body + b"\r\n--x--\r\n")
        return self.fetch("/api/analyze", method="POST", body=payload, request_timeout=60,
                          headers={"Content-Type": "multipart/form-data; boundary=x"})

    def test_file_name_never_changes_the_result(self):
        before = set(ROOT.iterdir())
        body = SAMPLES["passby_b.ogg"].read_bytes()
        results = []
        for name in ("healthy_normal.ogg", "crack_defect.ogg"):
            response = self.upload(name, body)
            assert response.code == 200
            data = json.loads(response.body)
            assert data.pop("file") == name
            results.append(data)
        assert results[0]["verdict"] == results[1]["verdict"]
        assert abs(results[0]["defect_score"] - results[1]["defect_score"]) < 1e-9
        assert set(ROOT.iterdir()) == before  # nothing left behind

    def test_every_sample_works(self):
        for name in SAMPLES:
            response = self.fetch("/api/analyze", method="POST", body=f"sample={name}", request_timeout=60)
            assert response.code == 200, name
            assert self.fetch(f"/samples/{name}").code == 200

    def test_model_summary(self):
        data = json.loads(self.fetch("/api/model").body)
        assert 0 <= data["test"]["false_alarms"] <= 1 and data["training_recordings"] > 0

    def test_bad_input(self):
        assert self.upload("notes.txt", b"hello").code == 415
        assert self.upload("broken.wav", b"not audio").code == 422
        assert self.fetch("/api/analyze", method="POST", body="sample=../app.py").code == 404
        assert self.fetch("/api/analyze", method="POST", body="").code == 400

    def test_pages(self):
        home = self.fetch("/")
        assert home.code == 200 and b"{{ORIGIN}}" not in home.body
        assert self.fetch("/workspace").code == 200
        assert self.fetch("/missing").code == 404
        assert self.fetch("/samples/app.py").code == 404
