"""Unified multi-view surveillance dataset loaders with explicit provenance and licenses."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import scipy.io
from PIL import Image

WORKBENCH_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = WORKBENCH_DIR.parent

VISDRONE_TO_CAT = {
    1: "pedestrian",
    2: "pedestrian",
    3: "non_motor_vehicle",
    4: "motor_vehicle",
    5: "motor_vehicle",
    6: "motor_vehicle",
    7: "non_motor_vehicle",
    8: "non_motor_vehicle",
    9: "motor_vehicle",
    10: "non_motor_vehicle",
}

COCO_TO_CAT = {
    0: "pedestrian",
    1: "non_motor_vehicle",
    2: "motor_vehicle",
    3: "non_motor_vehicle",
    5: "motor_vehicle",
    7: "motor_vehicle",
}


@dataclass(frozen=True)
class DatasetMeta:
    id: str
    name: str
    viewpoint: str
    license: str
    source: str
    target_modules: str
    notes: str


DATASET_REGISTRY: list[DatasetMeta] = [
    DatasetMeta(
        id="visdrone_val",
        name="VisDrone2019-DET-val",
        viewpoint="高空斜俯拍多视角交通监控 (30°–60° 俯角、远景小目标)",
        license="Academic / Research (AISKYEYE Lab, Tianjin University)",
        source="https://github.com/VisDrone/VisDrone-Dataset",
        target_modules="#02 车辆穿行 / #05 异常聚集",
        notes="10 类街区交通目标归并为 行人/非机动车/机动车 三类；重点评估面积 <1% 小目标召回率与端侧推理时延。",
    ),
    DatasetMeta(
        id="coco128_street",
        name="COCO 2017 (coco128 街景子集)",
        viewpoint="中低位平视街景路口视角",
        license="CC-BY-4.0 (COCO Consortium)",
        source="https://cocodataset.org/",
        target_modules="#02 车辆穿行",
        notes="常规平视机位对照，验证与高空斜俯拍视角的泛化差异。",
    ),
    DatasetMeta(
        id="shanghaitech_b",
        name="ShanghaiTech Part B (test)",
        viewpoint="城市商业街高空固定监控视角 (重度人头遮挡)",
        license="Academic / Research (ShanghaiTech University)",
        source="CVPR 2016 Single-Image Crowd Counting",
        target_modules="#01 大客流预警",
        notes="真实上海繁忙街道监控画面，用于对比密度回归 (DM-Count) 与目标检测 (YOLO26/YOLO11) 的计数误差。",
    ),
    DatasetMeta(
        id="cuhk_mall",
        name="CUHK Mall Dataset",
        viewpoint="固定高空连续监控视角 (2000 帧 + 透视标定)",
        license="Academic / Research (CUHK)",
        source="BMVC 2012 Feature Mining for Localised Crowd Counting",
        target_modules="#01 大客流 / 端侧并发吞吐",
        notes="单固定机位连续序列，用于验证时序计数稳定性与多路端侧并发承载能力。",
    ),
    DatasetMeta(
        id="fall_eval_suite",
        name="街区姿态防误报演练集 (#03)",
        viewpoint="街区广场/长椅平视与微俯视角",
        license="AI 合成合规素材（零真实监控、零肖像隐私）",
        source="fall-detection-guard/sample_data/manifest.json",
        target_modules="#03 晕倒跌倒识别",
        notes="包含真实倒地场景与坐下/蹲下拍照/系鞋带/弯腰等易混淆正常动作。",
    ),
]


def load_visdrone_samples(max_samples: int = 80, min_rel_area: float = 0.0003) -> list[dict[str, Any]]:
    base = WORKBENCH_DIR / "data_cache/visdrone/VisDrone2019-DET-val"
    img_dir = base / "images"
    ann_dir = base / "annotations"
    if not img_dir.is_dir():
        return []

    candidates = []
    for ann_path in sorted(ann_dir.glob("*.txt")):
        img_path = img_dir / f"{ann_path.stem}.jpg"
        if not img_path.is_file():
            continue
        with Image.open(img_path) as im:
            w, h = im.size
        boxes = []
        for line in ann_path.read_text().splitlines():
            parts = [p.strip() for p in line.split(",") if p.strip() != ""]
            if len(parts) < 6:
                continue
            bx, by, bw, bh, score, cat_id = map(int, parts[:6])
            if score == 0 or cat_id not in VISDRONE_TO_CAT or bw <= 0 or bh <= 0:
                continue
            x1, y1 = max(0.0, bx / w), max(0.0, by / h)
            x2, y2 = min(1.0, (bx + bw) / w), min(1.0, (by + bh) / h)
            area = (x2 - x1) * (y2 - y1)
            if area < min_rel_area:
                continue
            boxes.append({
                "category": VISDRONE_TO_CAT[cat_id],
                "bbox": [x1, y1, x2, y2],
                "area": area,
                "is_small": area < 0.01,
            })
        if len(boxes) >= 3:
            candidates.append({"path": img_path, "width": w, "height": h, "boxes": boxes})

    if not candidates:
        return []
    step = max(1, len(candidates) // max_samples)
    return candidates[::step][:max_samples]


def load_coco128_street(min_rel_area: float = 0.0005) -> list[dict[str, Any]]:
    base = WORKSPACE_ROOT / "traffic-intrusion-guard/data_cache/coco128"
    img_dir = base / "images/train2017"
    lbl_dir = base / "labels/train2017"
    if not lbl_dir.is_dir():
        return []
    samples = []
    for lf in sorted(lbl_dir.glob("*.txt")):
        img_path = img_dir / f"{lf.stem}.jpg"
        if not img_path.is_file():
            continue
        boxes = []
        for line in lf.read_text().splitlines():
            parts = line.split()
            cid = int(parts[0])
            if cid not in COCO_TO_CAT:
                continue
            cx, cy, bw, bh = map(float, parts[1:5])
            x1, y1 = max(0.0, cx - bw / 2), max(0.0, cy - bh / 2)
            x2, y2 = min(1.0, cx + bw / 2), min(1.0, cy + bh / 2)
            area = (x2 - x1) * (y2 - y1)
            if area < min_rel_area:
                continue
            boxes.append({
                "category": COCO_TO_CAT[cid],
                "bbox": [x1, y1, x2, y2],
                "area": area,
                "is_small": area < 0.01,
            })
        if len(boxes) >= 2 and any(b["category"] != "pedestrian" for b in boxes):
            samples.append({"path": img_path, "boxes": boxes})
    return samples


def load_shanghaitech_b(n: int = 50) -> list[tuple[Path, int]]:
    base = WORKSPACE_ROOT / "crowd-risk-guard/data_cache/shanghaitech/part_B_final/test_data"
    img_dir, gt_dir = base / "images", base / "ground_truth"
    if not img_dir.is_dir():
        return []
    paths = sorted(img_dir.glob("IMG_*.jpg"))
    step = max(1, len(paths) // n)
    out = []
    for p in paths[::step][:n]:
        mat = scipy.io.loadmat(str(gt_dir / f"GT_{p.stem}.mat"))
        gt = int(mat["image_info"][0, 0][0, 0][1][0, 0])
        out.append((p, gt))
    return out


def load_cuhk_mall(n: int = 40) -> list[tuple[Path, int]]:
    base = WORKSPACE_ROOT / "crowd-risk-guard/data_cache/mall/mall_dataset"
    if not (base / "mall_gt.mat").is_file():
        return []
    counts = scipy.io.loadmat(str(base / "mall_gt.mat"))["count"].flatten()
    indices = np.linspace(100, 1950, n, dtype=int)
    return [(base / "frames" / f"seq_{idx + 1:06d}.jpg", int(counts[idx])) for idx in indices]
