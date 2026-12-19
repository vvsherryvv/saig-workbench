"""Edge deployment preflight doctor (`make doctor`).

Verifies offline readiness for police LAN / edge box delivery:
- Python runtime & hardware acceleration (Apple MPS / CUDA / CPU)
- ffmpeg availability for RTSP/MP4 frame extraction
- 4 configured multi-view camera streams (MP4 or RTSP)
- Local offline model weights across #01-#09 (presence + size)
- Free disk space & local gateway/module health
"""
from __future__ import annotations

import json
import platform
import shutil
import sys
import urllib.request
from pathlib import Path

WORKBENCH_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = WORKBENCH_DIR.parent

REQUIRED_WEIGHTS = [
    ("#01 大客流 (SHB)", "crowd-risk-guard/models/DM-Count_SHB.pth"),
    ("#01 大客流 (QNRF)", "crowd-risk-guard/models/DM-Count_QNRF.pth"),
    ("#02 车辆穿行 (YOLO26m)", "traffic-intrusion-guard/models/yolo26m.pt"),
    ("#02 车辆穿行 (YOLO26s)", "traffic-intrusion-guard/models/yolo26s.pt"),
    ("#02 车辆穿行 (RT-DETR)", "traffic-intrusion-guard/models/rtdetr-l.pt"),
    ("#03 跌倒识别 (YOLO26m-Pose)", "fall-detection-guard/models/yolo26m-pose.pt"),
    ("#04 肢体冲突 (CLIP)", "conflict-guard/models/ViT-B-16.pt"),
    ("#05 异常聚集 (YOLO11m)", "gathering-guard/models/yolo11m.pt"),
    ("#06 刀具类物品 (CLIP)", "blade-guard/models/ViT-B-16.pt"),
    ("#07-#09 街区检索 (CLIP)", "street-suite/models/ViT-B-16.pt"),
]

REQUIRED_VIDEOS = [
    ("C01 高空天桥商业街 (#01)", "media/cameras/c01_overhead_crowd.mp4"),
    ("C02 高空十字路口 (#02)", "media/cameras/c02_overhead_traffic.mp4"),
    ("C03 高空步行广场 (#03)", "media/cameras/c03_overhead_plaza.mp4"),
    ("C04 高空商业连廊 (#04)", "media/cameras/c04_overhead_corridor.mp4"),
    ("C05 高空宽阔街口 (#05)", "media/cameras/c05_overhead_gathering.mp4"),
    ("C06 高空商铺街口 (#06)", "media/cameras/c06_overhead_alley.mp4"),
    ("C07 高空老街牌坊 (#07)", "media/cameras/c07_overhead_archway.mp4"),
    ("C08 高空临街通道 (#08)", "media/cameras/c08_overhead_cargo.mp4"),
    ("C09 高空清澈路口 (#09)", "media/cameras/c09_overhead_crossroad.mp4"),
]


def check_item(ok: bool, label: str, detail: str) -> bool:
    icon = "✅" if ok else "❌"
    print(f"  {icon} {label:28s} {detail}")
    return ok


def main() -> None:
    print("=== 江岸视界 · 端侧开箱交付体检 (Edge Preflight Doctor) ===")
    all_ok = True

    print("\n[1] 系统与工具链")
    all_ok &= check_item(sys.version_info >= (3, 10), "Python 版本", f"{platform.python_version()} ({platform.machine()})")
    ffmpeg = shutil.which("ffmpeg")
    all_ok &= check_item(bool(ffmpeg), "ffmpeg (RTSP/MP4抽帧)", ffmpeg or "未安装")
    free_gb = shutil.disk_usage(WORKBENCH_DIR).free / (1024**3)
    all_ok &= check_item(free_gb >= 2.0, "本地可用磁盘空间", f"{free_gb:.1f} GB")

    print("\n[2] 公开监控多视角视频流（4 路）")
    for label, rel in REQUIRED_VIDEOS:
        p = WORKBENCH_DIR / rel
        ok = p.is_file() and p.stat().st_size > 100_000
        all_ok &= check_item(ok, label, f"{p.stat().st_size / 1e6:.2f} MB" if ok else f"缺失 ({rel})")

    print("\n[3] 本地离线模型权重校验（零云端）")
    for label, rel in REQUIRED_WEIGHTS:
        p = WORKSPACE_ROOT / rel
        ok = p.is_file() and p.stat().st_size > 1_000_000
        all_ok &= check_item(ok, label, f"{p.stat().st_size / 1e6:.1f} MB" if ok else f"缺失 ({rel})")

    print("\n[4] 声明式配置与评测基线")
    for rel in ("configs/cameras.yaml", "configs/models.yaml", "eval/reports/benchmark_summary.json"):
        p = WORKBENCH_DIR / rel
        all_ok &= check_item(p.is_file(), rel, "就绪" if p.is_file() else "缺失")

    print("\n[5] 本机网关在线状态（可选）")
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=2) as r:
            st = json.loads(r.read().decode())
            up = sum(1 for v in st.values() if v)
            check_item(up == 7, "10/10 模块健康状态", f"{up}/7 后端引擎在线 (http://127.0.0.1:8000/)")
    except Exception:
        print("  ℹ️  工作台未运行（可执行 make up 启动）")

    print("\n" + ("✅ 端侧体检全部通过，满足离线开箱部署条件。" if all_ok else "⚠️ 存在缺失项，请按提示修复后再交付。"))
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
