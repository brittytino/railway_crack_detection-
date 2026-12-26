"""
Website server for the Railway Crack Detection System.

    python -m web.server                 website on :8000, workspace on :8501
    python -m web.server --no-workspace  website only

Built on Tornado, which Streamlit already installs.

Environment:
    PUBLIC_URL     public origin of the website, used in social/SEO tags
    WORKSPACE_URL  where the Streamlit workspace is reachable, if not on this host
"""

import argparse
import asyncio
import functools
import html
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import tornado.web

ROOT = Path(__file__).resolve().parent.parent
STATIC = Path(__file__).resolve().parent / "static"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.detection.detector import active_model  # noqa: E402
from web.analysis import UnreadableAudio, analyze, model_summary  # noqa: E402

logger = logging.getLogger("web")

MAX_UPLOAD = 50 * 1024 * 1024
EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg"}  # same list as the Streamlit uploader
SAMPLES = {**{f"passby_{x}.ogg": ROOT / "assets" / "samples" / f"passby_{x}.ogg" for x in "abcd"},
           "train_sound.mp3": ROOT / "assets" / "train_sound.mp3"}
CSP = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "media-src 'self' blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'")

executor = ThreadPoolExecutor(max_workers=2)


class Base(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("X-Content-Type-Options", "nosniff")
        self.set_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.set_header("Content-Security-Policy", CSP)

    @property
    def origin(self) -> str:
        if os.environ.get("PUBLIC_URL"):
            return os.environ["PUBLIC_URL"].rstrip("/")
        host = self.request.host
        if not re.fullmatch(r"[A-Za-z0-9.\-]+(:\d+)?|\[[0-9a-fA-F:]+\](:\d+)?", host):
            host = "localhost"
        return f"{self.request.protocol}://{host}"

    def page(self, name: str):
        body = (STATIC / name).read_text(encoding="utf-8")
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.set_header("Cache-Control", "no-cache")
        self.finish(body.replace("{{ORIGIN}}", html.escape(self.origin)))

    def write_error(self, status_code, **kwargs):
        if self.request.path.startswith("/api/"):
            self.finish({"error": "Something went wrong while analysing that file."})
        elif status_code == 404:
            self.page("404.html")
        else:
            super().write_error(status_code, **kwargs)


class Page(Base):
    def initialize(self, name):
        self.name = name

    def get(self):
        self.page(self.name)

    head = get


class NotFound(Base):
    def prepare(self):
        raise tornado.web.HTTPError(404)


class Robots(Base):
    def get(self):
        self.set_header("Content-Type", "text/plain")
        self.finish(f"User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /workspace\nSitemap: {self.origin}/sitemap.xml\n")


class Sitemap(Base):
    def get(self):
        self.set_header("Content-Type", "application/xml")
        self.finish('<?xml version="1.0" encoding="UTF-8"?>'
                    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                    f"<url><loc>{html.escape(self.origin)}/</loc></url></urlset>")


class Analyze(Base):
    def fail(self, status, message):
        self.set_status(status)
        self.finish({"error": message})

    async def post(self):
        loop = asyncio.get_running_loop()
        sample = self.get_body_argument("sample", None)
        if sample is not None:
            if sample not in SAMPLES:
                return self.fail(404, "There is no sample with that name.")
            return self.finish(await loop.run_in_executor(executor, sample_result, sample, active_model().stat().st_mtime))

        files = self.request.files.get("file")
        if not files:
            return self.fail(400, "Choose a recording first.")
        upload = files[0]
        filename = Path(upload["filename"].replace("\\", "/")).name
        suffix = Path(filename).suffix.lower()
        if suffix not in EXTENSIONS:
            return self.fail(415, "Use a WAV, MP3, FLAC or OGG file.")
        try:
            result = await loop.run_in_executor(executor, analyze_upload, upload["body"], filename, suffix)
        except UnreadableAudio as exc:
            return self.fail(422, str(exc))
        self.finish(result)


@functools.lru_cache(maxsize=len(SAMPLES))
def sample_result(name: str, model_time: float) -> str:
    """Cached until the model changes."""
    return json.dumps(analyze(SAMPLES[name], name))


def analyze_upload(body: bytes, filename: str, suffix: str) -> str:
    # Written under a random name and always removed, whatever the pipeline does.
    with tempfile.TemporaryDirectory(prefix="rail_") as folder:
        path = Path(folder) / f"upload{suffix}"
        path.write_bytes(body)
        return json.dumps(analyze(path, filename))


class Model(Base):
    def get(self):
        self.set_header("Cache-Control", "no-cache")
        self.finish(model_summary())


class Workspace(Base):
    """Tells the waiting page whether Streamlit is up, and where."""

    def initialize(self, port):
        self.port = port

    async def get(self):
        self.set_header("Cache-Control", "no-store")
        external = os.environ.get("WORKSPACE_URL")
        if external:
            return self.finish({"ready": True, "url": external.rstrip("/")})
        try:
            _, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", self.port), 1)
            writer.close()
            ready = True
        except (OSError, asyncio.TimeoutError):
            ready = False
        host = re.sub(r":\d+$", "", self.origin.split("://", 1)[1])
        self.finish({"ready": ready, "url": f"http://{host}:{self.port}"})


class Static(tornado.web.StaticFileHandler):
    def set_extra_headers(self, path):
        self.set_header("X-Content-Type-Options", "nosniff")
        long_lived = path.startswith(("fonts/", "vendor/"))
        self.set_header("Cache-Control", "public, max-age=31536000" if long_lived else "no-cache")


def make_app(workspace_port: int = 8501) -> tornado.web.Application:
    return tornado.web.Application([
        (r"/", Page, {"name": "index.html"}),
        (r"/workspace", Page, {"name": "workspace.html"}),
        (r"/robots\.txt", Robots),
        (r"/sitemap\.xml", Sitemap),
        (r"/api/analyze", Analyze),
        (r"/api/model", Model),
        (r"/api/workspace", Workspace, {"port": workspace_port}),
        (r"/samples/(passby_[abcd]\.ogg)", Static, {"path": str(ROOT / "assets" / "samples")}),
        (r"/samples/(train_sound\.mp3)", Static, {"path": str(ROOT / "assets")}),
        (r"/static/(.*)", Static, {"path": str(STATIC)}),
    ], default_handler_class=NotFound, compress_response=True)


async def serve(host, port, workspace_port):
    make_app(workspace_port).listen(port, address=host, max_body_size=MAX_UPLOAD + 64 * 1024,
                                    max_buffer_size=MAX_UPLOAD + 1024 * 1024, xheaders=True)
    await asyncio.Event().wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="use 0.0.0.0 to accept other machines")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--workspace-port", type=int, default=8501)
    parser.add_argument("--no-workspace", action="store_true", help="do not start Streamlit")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    child = None
    if not args.no_workspace:
        child = subprocess.Popen([
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.port", str(args.workspace_port), "--server.address", args.host,
            "--server.headless", "true"], cwd=ROOT)
    logger.info("Website:   http://localhost:%s", args.port)
    try:
        asyncio.run(serve(args.host, args.port, args.workspace_port))
    except KeyboardInterrupt:
        pass
    finally:
        if child:
            child.terminate()


if __name__ == "__main__":
    main()
