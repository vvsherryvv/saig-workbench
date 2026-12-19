from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import subprocess, os, sqlite3, json, re, threading, datetime, base64, time, mimetypes, platform, collections, shutil, tempfile

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
STARTED_AT = time.time()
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
tel_lock = threading.Lock()
telemetry = {
    i: {"requests": 0, "errors": 0, "latencies": collections.deque(maxlen=60)}
    for i in range(1, 8)
}


def _host_info():
    cpu = platform.processor() or platform.machine()
    ram_gb = 0.0
    try:
        cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True, timeout=1).strip()
        ram_gb = round(int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=1).strip()) / (1024**3), 1)
    except Exception:
        pass
    return {"cpu": cpu, "ram_gb": ram_gb, "python": platform.python_version(), "os": platform.system()}


HOST_INFO = _host_info()


def _parse_cameras_yaml():
    path = HERE / "configs/cameras.yaml"
    if not path.is_file():
        return []
    cams, cur = [], None
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("- id:"):
            if cur:
                cams.append(cur)
            cur = {"id": s.split(":", 1)[1].strip()}
        elif cur and ":" in s and not s.endswith(":"):
            k, v = s.split(":", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k in ("name", "primary_module", "weather", "viewpoint", "viewpoint_label", "mount_height_m", "resolution", "sample_fps", "recommended_detector", "crowd_model", "pose_model", "enabled_modules", "video_file", "stream_url", "dataset_source", "dataset_license"):
                cur[k] = v
    if cur:
        cams.append(cur)
    for c in cams:
        vf = c.get("video_file", "")
        if vf and (HERE / "media/cameras" / vf).is_file():
            c["video_url"] = f"/media/cameras/{vf}"
            c["source_kind"] = "rtsp" if c.get("stream_url") else "public_mp4"
    return cams


def _extract_camera_frames(cam_id: str, fps: float = 1.0, count: int = 4, start: float = 0.0):
    cams = {c["id"]: c for c in _parse_cameras_yaml()}
    cam = cams.get(cam_id.upper())
    if not cam:
        return None, "未知点位编号"
    src = cam.get("stream_url") or str(HERE / "media/cameras" / cam.get("video_file", ""))
    if not cam.get("stream_url") and not Path(src).is_file():
        return None, "监控视频未就绪，请先运行 python3 eval/prepare_camera_videos.py"
    ffmpeg = shutil.which("ffmpeg") or next((p for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg") if Path(p).is_file()), None)
    if not ffmpeg:
        return None, "本机未找到 ffmpeg，无法后端抽帧"
    fps = max(0.2, min(4.0, float(fps)))
    count = max(1, min(10, int(count)))
    start = max(0.0, min(18.0, float(start)))
    if not cam.get("stream_url"):
        # Local demo clips are 3.0s loops; auto-fit start/fps so all requested frames extract cleanly
        start = 0.0 if count > 1 else min(start, 2.2)
        if count > 1:
            fps = min(4.0, max(fps, round(count / 2.85, 2)))
    with tempfile.TemporaryDirectory() as tmp:
        out_pat = str(Path(tmp) / "f_%03d.jpg")
        cmd = [ffmpeg, "-y"]
        if not cam.get("stream_url"):
            cmd += ["-ss", f"{start:.2f}"]
        else:
            cmd += ["-rtsp_transport", "tcp"]
        cmd += ["-i", src, "-vf", f"fps={fps}", "-frames:v", str(count), "-q:v", "3", out_pat]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
        base_dt = datetime.datetime.now()
        interval_s = round(1.0 / fps, 3)
        frames = []
        for idx, p in enumerate(sorted(Path(tmp).glob("f_*.jpg"))):
            b64 = base64.b64encode(p.read_bytes()).decode()
            ts = (base_dt + datetime.timedelta(seconds=idx * interval_s)).isoformat(timespec="seconds")
            frames.append({
                "name": f"{cam['id']}_{idx + 1:02d}.jpg",
                "timestamp": ts,
                "data_url": f"data:image/jpeg;base64,{b64}",
            })
        return {"camera": cam, "fps": fps, "interval_s": interval_s, "frames": frames}, None


def _port_rss_mb():
    """Read live RSS memory (MB) per listening service port using standard macOS/Linux tools."""
    ports = [8000] + [8010 + 10 * i for i in range(7)]
    out = {}
    try:
        lsof = subprocess.check_output(
            ["lsof", "-nP", "-iTCP:" + ",".join(map(str, ports)), "-sTCP:LISTEN", "-Fn", "-Fp"],
            text=True,
            timeout=2,
            stderr=subprocess.DEVNULL,
        )
        pid_by_port, cur_pid = {}, None
        for line in lsof.splitlines():
            if line.startswith("p"):
                cur_pid = line[1:]
            elif line.startswith("n") and cur_pid and ":" in line:
                m = re.search(r":(\d+)$", line)
                if m:
                    pid_by_port[int(m.group(1))] = cur_pid
        if pid_by_port:
            ps = subprocess.check_output(
                ["ps", "-o", "pid=,rss=", "-p", ",".join(set(pid_by_port.values()))],
                text=True,
                timeout=2,
            )
            rss_by_pid = {}
            for line in ps.splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[1].isdigit():
                    rss_by_pid[parts[0]] = round(int(parts[1]) / 1024.0, 1)
            for port, pid in pid_by_port.items():
                if pid in rss_by_pid:
                    out[port] = rss_by_pid[pid]
    except Exception:
        pass
    return out


def _record_telemetry(service_idx: int, method: str, target: str, status: int, ms: float):
    is_api = target.startswith("/api/") or target in ("/search", "/observe")
    with tel_lock:
        t = telemetry[service_idx]
        t["requests"] += 1
        if status >= 400:
            t["errors"] += 1
        if is_api:
            t["latencies"].append(round(ms, 1))
    if is_api:
        try:
            with (local / "gateway.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": now(), "svc": dirs[service_idx - 1], "method": method, "path": target.split("?")[0], "status": status, "ms": round(ms, 1)}, ensure_ascii=False) + "\n")
        except OSError:
            pass


def _telemetry_payload():
    rss = _port_rss_mb()
    modules = []
    with tel_lock:
        for i, name in enumerate(dirs, 1):
            port = 8000 + i * 10
            t = telemetry[i]
            lats = sorted(t["latencies"])
            p50 = lats[len(lats) // 2] if lats else None
            p95 = lats[min(len(lats) - 1, int(len(lats) * 0.95))] if lats else None
            modules.append({
                "service_id": i,
                "name": name,
                "port": port,
                "online": bool(states.get(i)),
                "rss_mb": rss.get(port),
                "requests": t["requests"],
                "errors": t["errors"],
                "p50_ms": p50,
                "p95_ms": p95,
            })
    total_rss = round(sum(v for v in rss.values()), 1)
    return {
        "host": {**HOST_INFO, "uptime_sec": int(time.time() - STARTED_AT), "gateway_rss_mb": rss.get(8000)},
        "total_rss_mb": total_rss,
        "modules": modules,
        "cameras": _parse_cameras_yaml(),
        "compliance": {
            "offline_only": True,
            "face_recognition": False,
            "plate_recognition": False,
            "auto_enforcement": False,
            "human_review_required": True,
        },
    }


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
        if p == "/api/cameras":
            return self.send({"cameras": _parse_cameras_yaml()})
        m_ext = re.fullmatch(r"/api/cameras/(C(?:0[1-9]|1[0-2]))/extract", p, re.I)
        if m_ext:
            qs = parse_qs(urlsplit(self.path).query)
            fps = float(qs.get("fps", ["1"])[0])
            count = int(qs.get("count", ["4"])[0])
            start = float(qs.get("start", ["0"])[0])
            res, err = _extract_camera_frames(m_ext.group(1), fps=fps, count=count, start=start)
            return self.send(res) if res else self.send({"error": err}, code=404)
        m_vid = re.fullmatch(r"/media/cameras/([a-z0-9_]+\.mp4)", p)
        if m_vid:
            vp = HERE / "media/cameras" / m_vid.group(1)
            if not vp.is_file():
                return self.send({"error": "视频不存在"}, code=404)
            size = vp.stat().st_size
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes="):
                a, b = (rng[6:].split("-", 1) + [""])[:2]
                start_b = int(a) if a else 0
                end_b = min(size - 1, int(b)) if b else size - 1
                chunk = vp.read_bytes()[start_b : end_b + 1]
                self.send_response(206)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start_b}-{end_b}/{size}")
                self.send_header("Content-Length", str(len(chunk)))
                self.end_headers()
                self.wfile.write(chunk)
                return
            data_b = vp.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            self.wfile.write(data_b)
            return
        if p == "/api/telemetry":
            return self.send(_telemetry_payload())
        if p == "/api/benchmarks":
            bp = HERE / "eval/reports/benchmark_summary.json"
            return self.send(bp.read_bytes(), "application/json; charset=utf-8") if bp.is_file() else self.send({"error": "尚未生成评测报告，请运行 make eval"}, code=404)
        if p == "/excel" and data:
            from app.excel import spreadsheet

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
                            or not 0 <= cam < 12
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
            r"^/(api/|static/|samples/|sample_data/|camera_frames/|search|observe)", self.path
        ):
            target = self.path
        else:
            return self.send({}, code=404)
        n = int((m or ref)[1])
        svc_idx = min(n, 7)
        c = conn(n)
        t0 = time.perf_counter()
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
                    "<style>header .brand,header .compliance-strip,.guide-box{display:none!important}"
                    " .quick-hint{display:flex!important}"
                    " .topbar{position:static!important;justify-content:space-between!important;padding:8px 18px!important;gap:10px!important}"
                    " .guide-strip{margin-top:8px!important} .guide-strip:empty{display:none!important} .layout{padding-top:10px!important}"
                    " .card:has(#scenarioTabs),.card:has(#samples),#scenes,#weatherScenes,#tabs{display:none!important}"
                    + (
                        " header,#top .bar{display:none!important} main{padding-top:10px!important} .steps{margin:0 0 12px!important;padding:8px 14px!important}"
                        if n >= 7
                        else ""
                    )
                    + "</style>"
                )
                content = content.replace(b"</title>", b"</title>" + style.encode())
            _record_telemetry(svc_idx, self.command, target, r.status, (time.perf_counter() - t0) * 1000.0)
            self.send(content, mime, r.status)
        finally:
            c.close()

    def do_GET(self):
        try:
            self.handle_req()
        except (ValueError, KeyError, IndexError, TypeError):
            self.send({}, code=400)
        except OSError:
            if self.command == "GET" and re.fullmatch(r"/m/(?:10|[1-9])/", urlsplit(self.path).path):
                page = """<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="3">
                <body style="background:#091526;color:#c7e8ff;font:17px system-ui;text-align:center;padding:15vh">
                <h2>正在连接本地服务</h2>模型启动可能需要一些时间，每 3 秒自动重试。
                <p>如长时间未连接，请检查模块启动日志。</p></body>"""
                return self.send(page.encode(), "text/html; charset=utf-8", 503)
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
