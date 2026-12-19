"""Review workflow state-machine, deduplication, cross-day & Excel security tests."""
from __future__ import annotations

import base64
import http.client
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_review_state_machine_and_excel_export():
    with tempfile.TemporaryDirectory() as temp:
        os.environ["JA_STORAGE"] = temp
        from app import server

        server.local = Path(temp)
        server.local.mkdir(exist_ok=True)
        with server.db() as con:
            con.executescript(
                """CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, n INTEGER, cam INTEGER, created TEXT, title TEXT, image BLOB);
                 CREATE TABLE IF NOT EXISTS metadata(item INTEGER PRIMARY KEY,captured TEXT);
                 CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, item INTEGER, at TEXT, shift TEXT, action TEXT, note TEXT);"""
            )

        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            def post(payload, code=200, path="/records"):
                c = http.client.HTTPConnection(*srv.server_address)
                c.request("POST", path, json.dumps(payload), {"Host": "127.0.0.1:8000"})
                r = c.getresponse()
                body = r.read()
                assert r.status == code, (r.status, body[:100])
                return body

            sample_img = ROOT.parent / "crowd-risk-guard/sample_data/ai_rain.jpg"
            if sample_img.is_file():
                jpg_b64 = base64.b64encode(sample_img.read_bytes()).decode()
            else:
                jpg_b64 = "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////wgALCAABAAEBAREA/8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="

            case = {
                "n": 7,
                "cam": 10,  # C11 snow camera (verifies 12-camera C01-C12 range)
                "title": "模拟",
                "captured": "2026-12-18T13:12",
                "image": "data:image/jpeg;base64," + jpg_b64,
            }
            assert json.loads(post(case))["rows"][0]["captured"] == "2026-12-18 13:12:00"
            post(case, 409)
            event = dict(id=1, shift="一席", note="演练", action="已处置")
            post(event, 409)
            post(dict(event, action="确认"))
            post(dict(event, action="确认"), 409)
            orig_now = server.now
            server.now = lambda: "2026-12-19 09:00:00"
            try:
                assert len(json.loads(post(event))["logs"]) == 2
            finally:
                server.now = orig_now
            z = zipfile.ZipFile(
                io.BytesIO(post([["值班日报", "A&B", "公式", "=2+3"]], path="/excel"))
            )
            for f in z.namelist():
                ET.fromstring(z.read(f))
            sheet = z.read("xl/worksheets/sheet1.xml").decode()
            assert "值班日报" in sheet
            assert '<c t="inlineStr"><is><t>=2+3</t></is></c>' in sheet
            assert "<f>" not in sheet
        finally:
            srv.shutdown()


if __name__ == "__main__":
    test_review_state_machine_and_excel_export()
    print("review OK")
