"""Tests for the website server. Run with: python -m pytest tests/test_web.py"""

import json
import re
import sys
from pathlib import Path

import tornado.testing

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.models.smart_detector import SmartCrackDetector  # noqa: E402
from web.analysis import SIGNS  # noqa: E402
from web.server import SAMPLES, make_app  # noqa: E402

START = {"crack": 0.85, "normal": 0.15, "unknown": 0.5}


def features(tripped):
    return {key: limit * (2 if key in tripped else 0.5) for key, limit, _ in SIGNS}


def test_signs_match_the_detector():
    """The limits and weights shown on the site are the ones the detector uses."""
    detector = SmartCrackDetector()
    for key, limit, weight in SIGNS:
        below = detector._calculate_crack_probability(features([]), "unknown")
        above = detector._calculate_crack_probability(features([key]), "unknown")
        assert abs(above - below - weight) < 1e-9, key
        at_limit = {**features([]), key: limit}
        assert detector._calculate_crack_probability(at_limit, "unknown") == below, key
    for hint, base in START.items():
        expected = base if hint != "unknown" else 0.1
        assert abs(detector._calculate_crack_probability(features([]), hint) - expected) < 1e-9


def test_browser_copy_of_limits_matches():
    source = (ROOT / "web/static/js/signs.js").read_text(encoding="utf-8")
    found = {k: float(v) for k, v in re.findall(r"key: '(\w+)'.*?limit: ([\d.]+)", source)}
    assert found == {key: float(limit) for key, limit, _ in SIGNS}


class ServerTest(tornado.testing.AsyncHTTPTestCase):
    def get_app(self):
        return make_app()

    def upload(self, name, body):
        payload = (b'--x\r\nContent-Disposition: form-data; name="file"; filename="' + name.encode() +
                   b'"\r\nContent-Type: application/octet-stream\r\n\r\n' + body + b"\r\n--x--\r\n")
        return self.fetch("/api/analyze", method="POST", body=payload, request_timeout=60,
                          headers={"Content-Type": "multipart/form-data; boundary=x"})

    def test_upload_matches_the_pipeline_and_leaves_nothing_behind(self):
        before = set(ROOT.iterdir())
        response = self.upload("passing.mp3", SAMPLES["train_sound.mp3"].read_bytes())
        assert response.code == 200
        data = json.loads(response.body)
        assert data["name_hint"] == "unknown"
        assert data["named"] == data["sound_only"]
        score = 0.1 + sum(s["weight"] for s in data["signs"] if s["tripped"])
        assert abs(data["named"]["probability"] - score) < 1e-9
        assert set(ROOT.iterdir()) == before

    def test_file_name_influence_is_reported(self):
        response = self.fetch("/api/analyze", method="POST", body="sample=train_normal_audio.mp3", request_timeout=60)
        data = json.loads(response.body)
        assert data["name_hint"] == "normal"
        assert not data["named"]["is_crack"] and data["sound_only"]["is_crack"]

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
