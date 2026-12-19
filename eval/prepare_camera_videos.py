"""Build 12 3-second looping surveillance videos (C01-C09 positive module feeds + C10-C12 rain/snow weather feeds)
and a unified 1-frame-per-image surveillance gallery for #07 & #09.

Every module #01-#09 pairs 1-to-1 with its own curated positive surveillance stream (C01-C09),
plus 3 dedicated rain/snow harsh-weather surveillance cameras (C10-C12).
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


def _ffmpeg() -> str:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not Path(ff).is_file():
        raise RuntimeError("ffmpeg not found")
    return ff


def encode_3s_video(img_paths: list[Path], out_mp4: Path) -> None:
    """Encode 1..N positive surveillance images into a crisp 3-second looping H.264 surveillance clip."""
    ff = _ffmpeg()
    if len(img_paths) == 1:
        # Subtle slow surveillance camera pan/zoom (3.0s @ 15fps = 45 frames) so the live wall feels truly alive
        subprocess.run(
            [
                ff, "-y", "-loop", "1", "-i", str(img_paths[0]),
                "-vf", "scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:(ow-iw)/2:(oh-ih)/2:color=#050a14,zoompan=z='1+0.0012*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=45:s=768x432:fps=15",
                "-t", "3", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    # Multi-frame 3.0s sequence normalized to uniform 768x432
    dur = round(3.0 / len(img_paths), 4)
    tmp_dir = out_mp4.parent / f".tmp_{out_mp4.stem}"
    tmp_dir.mkdir(exist_ok=True)
    tmp_list = tmp_dir / "list.txt"
    try:
        lines = []
        norm_imgs = []
        for idx, p in enumerate(img_paths):
            norm = tmp_dir / f"f_{idx:02d}.jpg"
            subprocess.run(
                [
                    ff, "-y", "-i", str(p),
                    "-vf", "scale=768:432:force_original_aspect_ratio=decrease,pad=768:432:(ow-iw)/2:(oh-ih)/2:color=#050a14",
                    "-q:v", "2", str(norm),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            norm_imgs.append(norm)
            lines.append(f"file '{norm.resolve()}'")
            lines.append(f"duration {dur}")
        lines.append(f"file '{norm_imgs[-1].resolve()}'")
        tmp_list.write_text("\n".join(lines), encoding="utf-8")
        subprocess.run(
            [
                ff, "-y", "-f", "concat", "-safe", "0", "-i", str(tmp_list),
                "-r", "15", "-t", "3",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
                str(out_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> None:
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    for old in MEDIA_DIR.glob("*.mp4"):
        old.unlink()
    for old in FRAMES_DIR.glob("*.jpg"):
        old.unlink()

    specs = [
        ("C01", "c01_crowd_positive.mp4", 1, "巴公房子大客流监控", "晴天", [
            WORKSPACE_ROOT / "crowd-risk-guard/sample_data/shb_1_IMG_1.jpg",
            WORKSPACE_ROOT / "crowd-risk-guard/sample_data/shb_2_IMG_102.jpg",
            WORKSPACE_ROOT / "crowd-risk-guard/sample_data/shb_3_IMG_10.jpg",
            WORKSPACE_ROOT / "crowd-risk-guard/sample_data/shb_4_IMG_105.jpg",
        ]),
        ("C02", "c02_traffic_positive.mp4", 2, "黎黄陂路车辆穿行监控", "晴天", [
            WORKSPACE_ROOT / "traffic-intrusion-guard/sample_data/ai_ebike_weaving_crowd.jpg",
            WORKSPACE_ROOT / "traffic-intrusion-guard/sample_data/ai_car_intrusion_pedestrian.jpg",
        ]),
        ("C03", "c03_fall_positive.mp4", 3, "巴公南广场姿态监控", "晴天", [
            WORKSPACE_ROOT / "fall-detection-guard/sample_data/fall_1_plaza_elderly.jpg",
        ]),
        ("C04", "c04_conflict_positive.mp4", 4, "街心广场冲突监控", "晴天", [
            WORKSPACE_ROOT / "conflict-guard/sample_data/sequence/04.png",
            WORKSPACE_ROOT / "conflict-guard/sample_data/sequence/05.png",
            WORKSPACE_ROOT / "conflict-guard/sample_data/sequence/06.png",
            WORKSPACE_ROOT / "conflict-guard/sample_data/sequence/07.png",
        ]),
        ("C05", "c05_gathering_positive.mp4", 5, "街区异常聚集监控", "晴天", [
            WORKSPACE_ROOT / "gathering-guard/sample_data/plaza/01.png",
            WORKSPACE_ROOT / "gathering-guard/sample_data/plaza/02.png",
            WORKSPACE_ROOT / "gathering-guard/sample_data/plaza/03.png",
            WORKSPACE_ROOT / "gathering-guard/sample_data/plaza/04.png",
        ]),
        ("C06", "c06_blade_positive.mp4", 6, "步行街手持物监控", "晴天", [
            WORKSPACE_ROOT / "blade-guard/sample_data/wide/01.png",
        ]),
        ("C07", "c07_trace_positive.mp4", 7, "老街通道跨点溯源", "晴天", [
            WORKSPACE_ROOT / "street-suite/sample_data/a/01.png",
            WORKSPACE_ROOT / "street-suite/sample_data/a/05.png",
            WORKSPACE_ROOT / "street-suite/sample_data/a/09.png",
            WORKSPACE_ROOT / "street-suite/sample_data/a/13.png",
        ]),
        ("C08", "c08_mask_parcel_positive.mp4", 8, "江滩步道遮面停留监控", "晴天", [
            WORKSPACE_ROOT / "street-suite/sample_data/c/01.png",
            WORKSPACE_ROOT / "street-suite/sample_data/c/02.png",
            WORKSPACE_ROOT / "street-suite/sample_data/c/03.png",
            WORKSPACE_ROOT / "street-suite/sample_data/c/04.png",
        ]),
        ("C09", "c09_search_positive.mp4", 9, "街区多目标语义监控", "晴天", [
            WORKSPACE_ROOT / "street-suite/sample_data/a/02.png",
            WORKSPACE_ROOT / "street-suite/sample_data/a/03.png",
            WORKSPACE_ROOT / "street-suite/sample_data/a/04.png",
            WORKSPACE_ROOT / "street-suite/sample_data/c/05.png",
        ]),
        ("C10", "c10_weather_rain.mp4", 1, "雨雾低能见度街区监控", "雨天", [
            WORKSPACE_ROOT / "crowd-risk-guard/sample_data/ai_rain.jpg",
            WORKSPACE_ROOT / "traffic-intrusion-guard/sample_data/ai_rain.jpg",
            WORKSPACE_ROOT / "gathering-guard/sample_data/winter/01.png",
            WORKSPACE_ROOT / "gathering-guard/sample_data/winter/04.png",
        ]),
        ("C11", "c11_weather_snow.mp4", 2, "大雪步行街监控", "雪天", [
            WORKSPACE_ROOT / "crowd-risk-guard/sample_data/ai_snow.png",
            WORKSPACE_ROOT / "traffic-intrusion-guard/sample_data/ai_snow.png",
            WORKSPACE_ROOT / "gathering-guard/sample_data/winter/05.png",
            WORKSPACE_ROOT / "gathering-guard/sample_data/winter/08.png",
        ]),
        ("C12", "c12_weather_conflict.mp4", 4, "雨雪突发冲突监控", "雨雪", [
            WORKSPACE_ROOT / "conflict-guard/sample_data/weather/03.png",
            WORKSPACE_ROOT / "conflict-guard/sample_data/weather/11.png",
        ]),
    ]

    manifest = []
    for idx, (cid, mp4_name, mod, label, weather, imgs) in enumerate(specs):
        imgs = [p for p in imgs if p.is_file()]
        if not imgs:
            raise RuntimeError(f"Missing sample images for {cid}")
        out_mp4 = MEDIA_DIR / mp4_name
        encode_3s_video(imgs, out_mp4)
        print(f"[ok] {cid} ({weather}) -> {mp4_name} ({len(imgs)} imgs, {out_mp4.stat().st_size / 1e6:.2f} MB)", flush=True)

        # Save each distinct frame as 1 gallery image (1 frame = 1 image for #07 & #09)
        for k, src_img in enumerate(imgs):
            dst_jpg = FRAMES_DIR / f"{cid}_{k + 1:02d}.jpg"
            subprocess.run(
                [_ffmpeg(), "-y", "-i", str(src_img), "-vf", "scale=960:-2", "-q:v", "3", str(dst_jpg)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            total_min = 14 * 60 + 30 + idx * 7 + k * 2
            hh, mm = divmod(total_min, 60)
            manifest.append({
                "file": dst_jpg.name,
                "cam": idx,
                "cam_id": cid,
                "cam_name": label,
                "weather": weather,
                "time": f"{hh:02d}:{mm:02d}",
            })

    (FRAMES_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[ready] 12 3-second surveillance videos (9 positive + 3 rain/snow) + {len(manifest)} individual frames.")


if __name__ == "__main__":
    main()
