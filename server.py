from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit
import subprocess, os, sqlite3, json, re, threading, datetime, base64, time, mimetypes

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
dirs = [
    "crowd-risk-guard",
    "traffic-intrusion-guard",
    "fall-detection-guard",
    "conflict-guard",
    "gathering-guard",
    "blade-guard",
    "street-suite",
]
local = Path(os.environ.get("JA_STORAGE", HERE / "local"))
local.mkdir(exist_ok=True)


def db():
    return sqlite3.connect(local / "records.db", timeout=8)


with db() as con:
    con.executescript(
        """CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, n INTEGER, cam INTEGER, created TEXT, title TEXT, image BLOB);
 CREATE TABLE IF NOT EXISTS metadata(item INTEGER PRIMARY KEY,captured TEXT);
 CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, item INTEGER, at TEXT, shift TEXT, action TEXT, note TEXT);"""
    )


def now():
    return datetime.datetime.now().isoformat(" ", timespec="seconds")


def conn(n, t=150):
    return HTTPConnection("127.0.0.1", 8010 + 10 * min(n - 1, 6), timeout=t)


states = {}
children = {}


def check(n, start=False):
    try:
        c = conn(n, 2)
        c.request("GET", "/")
        r = c.getresponse()
        ok = r.status == 200 and b"<title>" in r.read()
        c.close()
    except OSError:
        ok = False
        if start and (ROOT / dirs[n - 1] / "start.sh").exists():
            with open(local / f"{n}.log", "ab") as f:
                children[n] = subprocess.Popen(
                    ["bash", "start.sh"],
                    cwd=ROOT / dirs[n - 1],
                    stdout=f,
                    stderr=f,
                    env={**os.environ, "PORT": str(8000 + n * 10)},
                )
    states[n] = ok


def watch(n):
    check(n, True)
    while True:
        time.sleep(5)
        check(n)


class Handler(BaseHTTPRequestHandler):
    def send(self, content, typ="application/json", code=200):
        if not isinstance(content, bytes):
            content = json.dumps(content, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(content)

    def handle_req(self):
        host = self.headers.get("Host")
        if (
            host not in ["127.0.0.1:8000", "localhost:8000"]
            or self.headers.get("Origin", "http://" + host) != "http://" + host
        ):
            return self.send({}, code=403)
        p = urlsplit(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        if length > 260 * 1024 * 1024:
            return self.send({}, code=413)
        data = self.rfile.read(length) if self.command == "POST" else None
        if p == "/health":
            return self.send(states.copy())
        if p == "/excel" and data:
            from excel import spreadsheet

            return self.send(
                spreadsheet(json.loads(data)),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        if p == "/records":
            with db() as con:
                if data is not None:
                    j = json.loads(data)
                    con.execute("BEGIN IMMEDIATE")
                    if "image" in j:
                        n, cam = int(j["n"]), int(j["cam"])
                        im = base64.b64decode(j["image"].split(",")[1], validate=True)
                        if (
                            not 1 <= n <= 9
                            or not 0 <= cam < 4
                            or not im.startswith(b"\xff\xd8")
                            or len(im) > 5000000
                        ):
                            raise ValueError()
                        captured = j.get("captured", "")
                        if captured:
                            captured = datetime.datetime.fromisoformat(
                                captured
                            ).isoformat(" ", timespec="seconds")
                        if con.execute(
                            "select 1 from cases left join metadata on item=cases.id where n=? and cam=? and coalesce(captured,'')=? and image=? and substr(created,1,10)=?",
                            (n, cam, captured, im, now()[:10]),
                        ).fetchone():
                            return self.send(
                                {
                                    "error": "今日已有相同模块、点位、拍摄时间和画面，请查看原记录。"
                                },
                                code=409,
                            )
                        row = con.execute(
                            "INSERT INTO cases(n,cam,created,title,image) VALUES (?,?,?,?,?)",
                            (n, cam, now(), str(j["title"])[:220], im),
                        )
                        con.execute(
                            "INSERT INTO metadata VALUES (?,?)",
                            (row.lastrowid, captured),
                        )
                    else:
                        item = int(j["id"])
                        action = j["action"]
                        shift = j["shift"].strip()
                        note = j["note"].strip()
                        if (
                            action not in ["确认", "误报", "已处置"]
                            or not shift
                            or not note
                            or not con.execute(
                                "select 1 from cases where id=?", (item,)
                            ).fetchone()
                        ):
                            raise ValueError()
                        last = con.execute(
                            "select action from history where item=? order by id desc limit 1",
                            (item,),
                        ).fetchone()
                        current = last[0] if last else "待复核"
                        if (
                            action == current
                            or (action == "已处置" and current != "确认")
                            or j.get("expected", current) != current
                        ):
                            return self.send(
                                {
                                    "error": "状态已变化或操作重复，请刷新并先确认再处置。"
                                },
                                code=409,
                            )
                        con.execute(
                            "INSERT INTO history(item,at,shift,action,note) VALUES (?,?,?,?,?)",
                            (item, now(), shift[:32], action, note[:300]),
                        )
                con.commit()
                con.row_factory = sqlite3.Row
                return self.send(
                    dict(
                        rows=list(
                            map(
                                dict,
                                con.execute(
                                    "select id,n,cam,created,title,captured from cases left join metadata on cases.id=metadata.item order by id desc"
                                ),
                            )
                        ),
                        logs=list(
                            map(
                                dict,
                                con.execute(
                                    "select item,at,shift,action,note from history order by id"
                                ),
                            )
                        ),
                    )
                )
        if re.fullmatch("/image/[0-9]+", p):
            with db() as con:
                row = con.execute(
                    "select image from cases where id=?", (int(p.split("/")[-1]),)
                ).fetchone()
                return (
                    self.send(row[0], "image/jpeg") if row else self.send({}, code=404)
                )
        if p in ["/", "/desk.js", "/desk.css"]:
            path = HERE / "ui" / ("index.html" if p == "/" else p[1:])
            return self.send(
                path.read_bytes(), mimetypes.guess_type(path)[0] + "; charset=utf-8"
            )
        m = re.match(r"^/m/(10|[1-9])/", self.path)
        ref = re.match(
            r"^/m/(10|[1-9])/", urlsplit(self.headers.get("Referer", "")).path
        )
        if m:
            target = self.path[m.end() - 1 :]
        elif ref and re.match(
            r"^/(api/|static/|samples/|sample_data/|search|observe)", self.path
        ):
            target = self.path
        else:
            return self.send({}, code=404)
        n = int((m or ref)[1])
        c = conn(n)
        try:
            c.request(
                self.command,
                target,
                data,
                {
                    "Content-Type": self.headers.get(
                        "Content-Type", "application/octet-stream"
                    )
                },
            )
            r = c.getresponse()
            content = r.read()
            mime = r.getheader("Content-Type", "application/octet-stream")
            if "text/html" in mime and target.split("?")[0] == "/":
                style = (
                    "<style>header .brand,header .compliance-strip{display:none!important} .topbar{position:static!important;justify-content:flex-end!important;padding:8px 18px!important}"
                    + ("header,#top{display:none!important}" if n >= 7 else "")
                    + "</style>"
                )
                content = content.replace(b"</title>", b"</title>" + style.encode())
            self.send(content, mime, r.status)
        finally:
            c.close()

    def do_GET(self):
        try:
            self.handle_req()
        except (ValueError, KeyError, IndexError, TypeError):
            self.send({}, code=400)
        except OSError:
            self.send({"error": "服务未就绪"}, code=503)

    do_POST = do_GET

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    for n in range(1, 8):
        threading.Thread(target=watch, args=(n,), daemon=True).start()
    print("http://127.0.0.1:8000", flush=True)
    try:
        server.serve_forever()
    finally:
        for proc in children.values():
            if proc.poll() is None:
                proc.terminate()
