"""Prepare 4 compliant public multi-view surveillance video feeds for live edge preview & frame extraction.

All feeds come strictly from open/academic public datasets with explicit licenses (no unauthorized CCTV):
- C01: CUHK Mall Dataset (2000 fixed elevated surveillance frames -> H.264 MP4)
- C02: Intel IoT DevKit sample-videos (person-bicycle-car-detection.mp4)
- C03: Intel IoT DevKit sample-videos (people-detection.mp4)
- C04: Intel IoT DevKit sample-videos (car-detection.mp4)
"""
from __future__ import annotations

import shutil
import subprocess
import urllib.request
from pathlib import Path

WORKBENCH_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = WORKBENCH_DIR.parent
MEDIA_DIR = WORKBENCH_DIR / "media/cameras"

INTEL_VIDEOS = {
    "c02_mixed_traffic.mp4": "https://github.com/intel-iot-devkit/sample-videos/raw/master/person-bicycle-car-detection.mp4",
    "c03_corridor_people.mp4": "https://github.com/intel-iot-devkit/sample-videos/raw/master/people-detection.mp4",
    "c04_intersection_traffic.mp4": "https://github.com/intel-iot-devkit/sample-videos/raw/master/car-detection.mp4",
}


def download(url: str, dest: Path) -> None:
    if dest.is_file() and dest.stat().st_size > 200_000:
        print(f"[skip] {dest.name} ({dest.stat().st_size / 1e6:.2f} MB)")
        return
    tmp = dest.with_suffix(".mp4.part")
    print(f"[download] {dest.name} <- {url}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "jiangan-edge-cameras/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f, length=1 << 18)
    # Transcode/remux with faststart + H.264 yuv420p so every browser plays smoothly with HTTP Range
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run(
            [
                ffmpeg, "-y", "-i", str(tmp),
                "-t", "20",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
                str(dest),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tmp.unlink(missing_ok=True)
    else:
        tmp.replace(dest)
    print(f"[ok] {dest.name} ({dest.stat().st_size / 1e6:.2f} MB)", flush=True)


def build_cuhk_mall_video(dest: Path) -> None:
    if dest.is_file() and dest.stat().st_size > 200_000:
        print(f"[skip] {dest.name} ({dest.stat().st_size / 1e6:.2f} MB)")
        return
    frames_dir = WORKSPACE_ROOT / "crowd-risk-guard/data_cache/mall/mall_dataset/frames"
    ffmpeg = shutil.which("ffmpeg")
    if not frames_dir.is_dir() or not ffmpeg:
        raise RuntimeError("CUHK Mall frames or ffmpeg not available")
    print(f"[encode] {dest.name} from CUHK Mall frames (300 frames @ 15fps = 20s)", flush=True)
    subprocess.run(
        [
            ffmpeg, "-y", "-framerate", "15",
            "-start_number", "101",
            "-i", str(frames_dir / "seq_%06d.jpg"),
            "-frames:v", "300",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(dest),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[ok] {dest.name} ({dest.stat().st_size / 1e6:.2f} MB)", flush=True)


def main() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    build_cuhk_mall_video(MEDIA_DIR / "c01_crowd_mall.mp4")
    for name, url in INTEL_VIDEOS.items():
        download(url, MEDIA_DIR / name)
    print("[ready] All 4 public multi-view surveillance video streams prepared.")


if __name__ == "__main__":
    main()
