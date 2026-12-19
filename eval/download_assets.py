"""Download offline evaluation assets (YOLO26 official weights + VisDrone2019-DET-val).

Large datasets and model weights are kept under data_cache/ and models/ (gitignored)
so the repository stays lightweight while remaining 100% reproducible.
"""
from __future__ import annotations

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

WORKBENCH_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = WORKBENCH_DIR.parent
EVAL_CACHE = WORKBENCH_DIR / "data_cache"
YOLO26_DIR = EVAL_CACHE / "yolo26"
VISDRONE_DIR = EVAL_CACHE / "visdrone"

YOLO26_URLS = {
    "yolo26n.pt": "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.pt",
    "yolo26s.pt": "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt",
    "yolo26m.pt": "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt",
    "yolo26m-pose.pt": "https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m-pose.pt",
}
VISDRONE_URL = "https://github.com/ultralytics/assets/releases/download/v0.0.0/VisDrone2019-DET-val.zip"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 1_000_000:
        print(f"[skip] {dest.name} ({dest.stat().st_size / 1e6:.1f} MB, sha256={sha256_file(dest)})")
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"[download] {dest.name} <- {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "jiangan-edge-eval/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f, length=1 << 20)
    tmp.replace(dest)
    print(f"[ok] {dest.name} ({dest.stat().st_size / 1e6:.1f} MB, sha256={sha256_file(dest)})", flush=True)
    return dest


def main() -> None:
    YOLO26_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in YOLO26_URLS.items():
        download(url, YOLO26_DIR / name)

    # Copy runtime YOLO26 weights into #02 and #03 local models/ directories for offline inference
    for src_name, dst in [
        ("yolo26s.pt", WORKSPACE_ROOT / "traffic-intrusion-guard/models/yolo26s.pt"),
        ("yolo26m.pt", WORKSPACE_ROOT / "traffic-intrusion-guard/models/yolo26m.pt"),
        ("yolo26m-pose.pt", WORKSPACE_ROOT / "fall-detection-guard/models/yolo26m-pose.pt"),
    ]:
        if dst.parent.is_dir() and not dst.is_file():
            shutil.copy2(YOLO26_DIR / src_name, dst)
            print(f"[sync] copied {src_name} -> {dst.relative_to(WORKSPACE_ROOT)}")

    zip_path = download(VISDRONE_URL, VISDRONE_DIR / "VisDrone2019-DET-val.zip")
    extracted = VISDRONE_DIR / "VisDrone2019-DET-val"
    if not (extracted / "images").is_dir():
        print("[extract] VisDrone2019-DET-val.zip ...", flush=True)
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(VISDRONE_DIR)
    n_imgs = len(list((extracted / "images").glob("*.jpg")))
    n_anns = len(list((extracted / "annotations").glob("*.txt")))
    print(f"[ready] VisDrone2019-DET-val: {n_imgs} images, {n_anns} annotations")


if __name__ == "__main__":
    main()
