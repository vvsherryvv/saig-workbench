"""Build 9 high-angle overhead public surveillance video feeds (C01-C09) and a 36-frame surveillance gallery.

Every single feed is a real elevated / overhead public surveillance dataset sequence
(VisDrone2019-DET-val + CUHK Mall), with explicit open/academic provenance and zero unauthorized CCTV.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

WORKBENCH_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = WORKBENCH_DIR.parent
MEDIA_DIR = WORKBENCH_DIR / "media/cameras"
FRAMES_DIR = WORKBENCH_DIR / "media/frames"
VISDRONE_IMG = WORKBENCH_DIR / "data_cache/visdrone/VisDrone2019-DET-val/images"
MALL_IMG = WORKSPACE_ROOT / "crowd-risk-guard/data_cache/mall/mall_dataset/frames"

# 9 distinct elevated/overhead public surveillance camera sequences matched 1-to-1 to #01-#09
CAMERA_SPECS = [
    ("C01", "c01_overhead_crowd.mp4", "visdrone", "0000295", "高空天桥商业街（大客流）"),
    ("C02", "c02_overhead_traffic.mp4", "visdrone", "0000291", "高空十字路口（人车混行）"),
    ("C03", "c03_overhead_plaza.mp4", "visdrone", "0000069", "高空步行广场（姿态监测）"),
    ("C04", "c04_overhead_corridor.mp4", "mall", "mall", "高空商业连廊（人流互动）"),
    ("C05", "c05_overhead_gathering.mp4", "visdrone", "0000356", "高空宽阔街口（人群汇聚）"),
    ("C06", "c06_overhead_alley.mp4", "visdrone", "0000193", "高空商铺街口（手持核查）"),
    ("C07", "c07_overhead_archway.mp4", "visdrone", "0000287", "高空老街牌坊（跨点溯源）"),
    ("C08", "c08_overhead_cargo.mp4", "visdrone", "0000213", "高空临街通道（包裹停留）"),
    ("C09", "c09_overhead_crossroad.mp4", "visdrone", "0000330", "高空清澈路口（语义检索）"),
]


def _ffmpeg() -> str:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not Path(ff).is_file():
        raise RuntimeError("ffmpeg not found")
    return ff


def encode_sequence_to_mp4(img_paths: list[Path], out_mp4: Path, fps: int = 3) -> None:
    """Encode real surveillance image sequence into smooth looping H.264 MP4 (with ping-pong repeat >= 12s)."""
    ff = _ffmpeg()
    # Build concat list repeating forward so video lasts ~14s smoothly
    tmp_list = out_mp4.with_suffix(".txt")
    # Repeat frames enough times for smooth playback
    seq = list(img_paths)
    if len(seq) < 16:
        seq = (seq + list(reversed(seq[1:-1]))) * 2
    lines = []
    dur = round(1.0 / fps, 4)
    for p in seq:
        lines.append(f"file '{p.resolve()}'")
        lines.append(f"duration {dur}")
    lines.append(f"file '{seq[-1].resolve()}'")
    tmp_list.write_text("\n".join(lines), encoding="utf-8")
    try:
        subprocess.run(
            [
                ff, "-y", "-f", "concat", "-safe", "0", "-i", str(tmp_list),
                "-vf", "scale=768:-2:flags=lanczos",
                "-r", "12", "-c:v", "libx264", "-preset", "veryfast", "-crf", "27",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        tmp_list.unlink(missing_ok=True)


def main() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    # Clean old videos/frames so only the 9 overhead feeds remain
    for old in MEDIA_DIR.glob("*.mp4"):
        old.unlink()
    for old in FRAMES_DIR.glob("*.jpg"):
        old.unlink()

    manifest = []
    for idx, (cid, mp4_name, kind, seq_id, label) in enumerate(CAMERA_SPECS):
        if kind == "visdrone":
            paths = sorted(VISDRONE_IMG.glob(f"{seq_id}_*.jpg"))
            fps = 2
            dataset_name = f"VisDrone2019-DET-val (seq {seq_id})"
        else:
            paths = [MALL_IMG / f"seq_{n:06d}.jpg" for n in range(101, 281, 4)]
            fps = 6
            dataset_name = "CUHK Mall Dataset"

        if not paths:
            raise RuntimeError(f"No frames found for {cid} ({kind}:{seq_id})")

        out_mp4 = MEDIA_DIR / mp4_name
        encode_sequence_to_mp4(paths, out_mp4, fps=fps)
        print(f"[ok] {cid} -> {mp4_name} ({len(paths)} src frames, {out_mp4.stat().st_size / 1e6:.2f} MB)", flush=True)

        # Pick 4 well-spaced individual surveillance frames for #07 & #09 (1 frame = 1 gallery image)
        pick_indices = [int(round(k * (len(paths) - 1) / 3)) for k in range(4)]
        for k, pi in enumerate(pick_indices):
            dst_jpg = FRAMES_DIR / f"{cid}_{k + 1:02d}.jpg"
            subprocess.run(
                [_ffmpeg(), "-y", "-i", str(paths[pi]), "-vf", "scale=960:-2", "-q:v", "3", str(dst_jpg)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            # Stagger simulated surveillance capture times across afternoon 14:30-16:00
            total_min = 14 * 60 + 30 + idx * 8 + k * 2
            hh, mm = divmod(total_min, 60)
            manifest.append({
                "file": dst_jpg.name,
                "cam": idx,
                "cam_id": cid,
                "cam_name": label,
                "time": f"{hh:02d}:{mm:02d}",
                "dataset": dataset_name,
            })

    (FRAMES_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[ready] 9 overhead surveillance videos + {len(manifest)} individual surveillance frames generated.")


if __name__ == "__main__":
    main()
