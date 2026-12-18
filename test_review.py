import tempfile, os, threading, json, base64, http.client, zipfile, io, xml.etree.ElementTree as ET
from pathlib import Path

with tempfile.TemporaryDirectory() as temp:
    os.environ["JA_STORAGE"] = temp
    import server

    srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def post(payload, code=200, path="/records"):
        c = http.client.HTTPConnection(*srv.server_address)
        c.request("POST", path, json.dumps(payload), {"Host": "127.0.0.1:8000"})
        r = c.getresponse()
        body = r.read()
        assert r.status == code, (r.status, body[:100])
        return body

    case = {
        "n": 7,
        "cam": 2,
        "title": "模拟",
        "captured": "2026-12-18T13:12",
        "image": "data:image/jpeg;base64,"
        + base64.b64encode(
            Path("../crowd-risk-guard/sample_data/ai_rain.jpg").read_bytes()
        ).decode(),
    }
    assert json.loads(post(case))["rows"][0]["captured"] == "2026-12-18 13:12:00"
    post(case, 409)
    event = dict(id=1, shift="一席", note="演练", action="已处置")
    post(event, 409)
    post(dict(event, action="确认"))
    post(dict(event, action="确认"), 409)
    server.now = lambda: "2026-12-19 09:00:00"
    assert len(json.loads(post(event))["logs"]) == 2
    z = zipfile.ZipFile(
        io.BytesIO(post([["值班日报", "A&B", "公式", "=2+3"]], path="/excel"))
    )
    for f in z.namelist():
        ET.fromstring(z.read(f))
    assert "值班日报" in z.read("xl/worksheets/sheet1.xml").decode()
    srv.shutdown()
    print("review OK")
