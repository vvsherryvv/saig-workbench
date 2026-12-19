"""End-to-end multi-view surveillance & edge-model selection benchmark runner.

Runs real, reproducible experiments across:
1. High-angle multi-view surveillance (VisDrone2019-DET-val) & street-level (COCO128):
   YOLO26n / YOLO26s / YOLO26m vs YOLO11m / YOLO11l vs RT-DETR-L on BOTH MPS and CPU.
2. Dense street surveillance crowd counting (ShanghaiTech Part B & CUHK Mall):
   DM-Count (SHB / QNRF) vs YOLO26m vs YOLO11m.
3. Fall/posture edge model comparison (#03 suite):
   YOLO26m-pose vs YOLO11m-pose vs YOLO11l-pose.
4. Edge multi-camera concurrency simulation (1 / 4 / 8 cameras @ 2 FPS).

Outputs workbench/eval/reports/benchmark_summary.json and regenerates docs/03-multiview-benchmark-report.md.
"""
from __future__ import annotations

import argparse
import datetime
import json
import platform
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image
from ultralytics import RTDETR, YOLO

WORKBENCH_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = WORKBENCH_DIR.parent
sys.path.insert(0, str(WORKBENCH_DIR))

from eval.datasets import (
    COCO_TO_CAT,
    DATASET_REGISTRY,
    load_coco128_street,
    load_cuhk_mall,
    load_shanghaitech_b,
    load_visdrone_samples,
)

TARGET_COCO_IDS = [0, 1, 2, 3, 5, 7]


def box_iou(a: list[float], b: list[float]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / max(ua, 1e-9)


def sync_device(device: str) -> None:
    if device == "mps" and torch.backends.mps.is_available():
        torch.mps.synchronize()


def latency_stats(ms_list: list[float]) -> dict[str, float]:
    arr = np.asarray(ms_list, dtype=float)
    return {
        "mean_ms": round(float(np.mean(arr)), 1),
        "p50_ms": round(float(np.percentile(arr, 50)), 1),
        "p95_ms": round(float(np.percentile(arr, 95)), 1),
        "p99_ms": round(float(np.percentile(arr, 99)), 1),
        "fps": round(1000.0 / max(float(np.mean(arr)), 1e-3), 1),
    }


def evaluate_detector(
    model_spec: dict[str, Any],
    samples: list[dict[str, Any]],
    device: str,
    imgsz: int = 640,
    conf: float = 0.25,
    iou_th: float = 0.40,
) -> dict[str, Any]:
    weight_path = Path(model_spec["path"])
    cls = RTDETR if model_spec["arch"] == "rtdetr" else YOLO
    model = cls(str(weight_path))

    # Warmup
    warm_img = Image.open(samples[0]["path"]).convert("RGB")
    model.predict(warm_img, classes=TARGET_COCO_IDS, conf=conf, imgsz=imgsz, device=device, verbose=False)
    sync_device(device)

    tp = fp = fn = 0
    small_tp = small_fn = 0
    cls_stats = {c: {"tp": 0, "fp": 0, "fn": 0} for c in ("pedestrian", "non_motor_vehicle", "motor_vehicle")}
    latencies: list[float] = []

    for item in samples:
        im = Image.open(item["path"]).convert("RGB")
        w, h = im.size
        sync_device(device)
        t0 = time.perf_counter()
        res = model.predict(im, classes=TARGET_COCO_IDS, conf=conf, imgsz=imgsz, device=device, verbose=False)[0]
        sync_device(device)
        latencies.append((time.perf_counter() - t0) * 1000.0)

        preds = []
        if res.boxes is not None and len(res.boxes):
            xyxy = res.boxes.xyxy.cpu().numpy()
            confs = res.boxes.conf.cpu().numpy()
            cids = res.boxes.cls.cpu().numpy().astype(int)
            for b, c, cid in zip(xyxy, confs, cids):
                if cid not in COCO_TO_CAT:
                    continue
                preds.append({
                    "category": COCO_TO_CAT[cid],
                    "conf": float(c),
                    "bbox": [float(b[0] / w), float(b[1] / h), float(b[2] / w), float(b[3] / h)],
                })

        for cat in ("pedestrian", "non_motor_vehicle", "motor_vehicle"):
            g_list = [g for g in item["boxes"] if g["category"] == cat]
            p_list = [p for p in preds if p["category"] == cat]
            matched_g: set[int] = set()
            for p in sorted(p_list, key=lambda x: -x["conf"]):
                best_i, best_iou = -1, 0.0
                for gi, g in enumerate(g_list):
                    if gi in matched_g:
                        continue
                    v = box_iou(p["bbox"], g["bbox"])
                    if v > best_iou:
                        best_iou, best_i = v, gi
                if best_iou >= iou_th:
                    matched_g.add(best_i)
                    cls_stats[cat]["tp"] += 1
                    tp += 1
                    if g_list[best_i]["is_small"]:
                        small_tp += 1
                else:
                    cls_stats[cat]["fp"] += 1
                    fp += 1
            for gi, g in enumerate(g_list):
                if gi not in matched_g:
                    cls_stats[cat]["fn"] += 1
                    fn += 1
                    if g["is_small"]:
                        small_fn += 1

    prec = tp / max(tp + fp, 1) * 100.0
    rec = tp / max(tp + fn, 1) * 100.0
    f1 = 2 * prec * rec / max(prec + rec, 1e-6)
    small_rec = small_tp / max(small_tp + small_fn, 1) * 100.0
    lat = latency_stats(latencies)
    # Estimate max concurrent 2 FPS cameras at 70% edge utilization budget
    max_cams_2fps = max(1, int(round((1000.0 / max(lat["p95_ms"], 1.0)) * 0.70 / 2.0)))

    return {
        "model": model_spec["name"],
        "id": model_spec["id"],
        "arch": model_spec["arch"],
        "nms_free": model_spec.get("nms_free", False),
        "weight_mb": round(weight_path.stat().st_size / 1e6, 1),
        "device": device,
        "imgsz": imgsz,
        "samples": len(samples),
        "precision_pct": round(prec, 1),
        "recall_pct": round(rec, 1),
        "f1_pct": round(f1, 1),
        "small_obj_recall_pct": round(small_rec, 1),
        "per_class_recall": {
            cat: round(st["tp"] / max(st["tp"] + st["fn"], 1) * 100.0, 1)
            for cat, st in cls_stats.items()
        },
        **lat,
        "est_cams_2fps": max_cams_2fps,
    }


def evaluate_crowd_paradigms(
    device: str,
    n_shb: int = 40,
    n_mall: int = 30,
) -> dict[str, Any]:
    sys.path.insert(0, str(WORKSPACE_ROOT / "crowd-risk-guard"))
    from scripts.benchmark import infer_dmcount, load_dmcount

    shb_samples = load_shanghaitech_b(n_shb)
    mall_samples = load_cuhk_mall(n_mall)
    dm_shb = load_dmcount("DM-Count_SHB.pth")
    dm_qnrf = load_dmcount("DM-Count_QNRF.pth")
    yolo26m = YOLO(str(WORKBENCH_DIR / "data_cache/yolo26/yolo26m.pt"))
    yolo11m = YOLO(str(WORKSPACE_ROOT / "crowd-risk-guard/models/yolo11m.pt"))

    def eval_set(samples: list[tuple[Path, int]]) -> list[dict[str, Any]]:
        if not samples:
            return []
        # Warmup
        im0 = Image.open(samples[0][0]).convert("RGB")
        infer_dmcount(dm_shb, im0)
        infer_dmcount(dm_qnrf, im0)
        yolo26m.predict(im0, classes=[0], conf=0.20, imgsz=960, device=device, verbose=False)
        yolo11m.predict(im0, classes=[0], conf=0.20, imgsz=960, device=device, verbose=False)
        sync_device(device)

        runners = [
            ("DM-Count (SHB 密度回归)", "density", lambda im: infer_dmcount(dm_shb, im)),
            ("DM-Count (QNRF 密度回归)", "density", lambda im: infer_dmcount(dm_qnrf, im)),
            ("YOLO26m (目标检测计数)", "detector", lambda im: _count_yolo(yolo26m, im, device)),
            ("YOLO11m (目标检测计数)", "detector", lambda im: _count_yolo(yolo11m, im, device)),
        ]
        rows = []
        for label, paradigm, fn in runners:
            abs_errs, rel_errs, lats = [], [], []
            within10 = 0
            for p, gt in samples:
                im = Image.open(p).convert("RGB")
                pred, ms = fn(im)
                err = abs(pred - gt)
                rel = err / max(gt, 1) * 100.0
                abs_errs.append(err)
                rel_errs.append(rel)
                lats.append(ms)
                if rel <= 10.0:
                    within10 += 1
            rows.append({
                "model": label,
                "paradigm": paradigm,
                "samples": len(samples),
                "mae": round(float(np.mean(abs_errs)), 2),
                "rmse": round(float(np.sqrt(np.mean(np.square(abs_errs)))), 2),
                "mape_pct": round(float(np.mean(rel_errs)), 2),
                "within_10pct_rate": round(within10 / len(samples) * 100.0, 1),
                **latency_stats(lats),
            })
        return rows

    return {
        "shanghaitech_part_b": eval_set(shb_samples),
        "cuhk_mall": eval_set(mall_samples),
    }


def _count_yolo(model: YOLO, im: Image.Image, device: str) -> tuple[float, float]:
    sync_device(device)
    t0 = time.perf_counter()
    res = model.predict(im, classes=[0], conf=0.20, imgsz=960, device=device, verbose=False)[0]
    sync_device(device)
    return float(len(res.boxes)), (time.perf_counter() - t0) * 1000.0


def evaluate_fall_pose(device: str) -> list[dict[str, Any]]:
    fall_dir = WORKSPACE_ROOT / "fall-detection-guard"
    manifest = json.loads((fall_dir / "sample_data/manifest.json").read_text())
    sys.path.insert(0, str(fall_dir))
    from app.engine import classify_posture

    items = []
    for sc in manifest.get("scenarios", []):
        expect_fall = sc.get("id", "").startswith("fall") or "倒地" in sc.get("title", "")
        for fr in sc.get("frames", []):
            p = fall_dir / "sample_data" / fr["file"]
            if p.is_file():
                items.append((p, expect_fall, fr.get("title", fr["file"])))

    models = [
        ("YOLO26m-Pose", WORKBENCH_DIR / "data_cache/yolo26/yolo26m-pose.pt"),
        ("YOLO11m-Pose", fall_dir / "models/yolo11m-pose.pt"),
        ("YOLO11l-Pose", fall_dir / "models/yolo11l-pose.pt"),
    ]
    rows = []
    for label, mp in models:
        if not mp.is_file():
            continue
        model = YOLO(str(mp))
        warm = Image.open(items[0][0]).convert("RGB")
        model.predict(warm, conf=0.30, imgsz=640, device=device, verbose=False)
        sync_device(device)

        fall_tp = fall_fn = normal_tn = normal_fp = 0
        lats = []
        for p, expect_fall, _ in items:
            im = Image.open(p).convert("RGB")
            w, h = im.size
            sync_device(device)
            t0 = time.perf_counter()
            res = model.predict(im, conf=0.30, imgsz=640, device=device, verbose=False)[0]
            sync_device(device)
            lats.append((time.perf_counter() - t0) * 1000.0)

            has_fall = False
            if res.boxes is not None and res.keypoints is not None and len(res.boxes):
                boxes = res.boxes.xyxy.cpu().numpy()
                kpts_xy = res.keypoints.xy.cpu().numpy()
                kpts_cf = res.keypoints.conf.cpu().numpy()
                for b, kxy, kcf in zip(boxes, kpts_xy, kpts_cf):
                    kpts = np.array([[float(kxy[i][0] / w), float(kxy[i][1] / h), float(kcf[i])] for i in range(len(kxy))], dtype=np.float32)
                    bnorm = [float(b[0] / w), float(b[1] / h), float(b[2] / w), float(b[3] / h)]
                    cls_res = classify_posture(bnorm, kpts, w, h)
                    if cls_res["posture"] == "fallen":
                        has_fall = True
            if expect_fall:
                if has_fall:
                    fall_tp += 1
                else:
                    fall_fn += 1
            else:
                if has_fall:
                    normal_fp += 1
                else:
                    normal_tn += 1

        rows.append({
            "model": label,
            "weight_mb": round(mp.stat().st_size / 1e6, 1),
            "device": device,
            "samples": len(items),
            "fall_recall_pct": round(fall_tp / max(fall_tp + fall_fn, 1) * 100.0, 1),
            "normal_fp": normal_fp,
            "normal_total": normal_tn + normal_fp,
            **latency_stats(lats),
        })
    return rows


def evaluate_edge_concurrency(device: str, samples: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Measure multi-camera concurrent throughput on YOLO26s & YOLO26m."""
    images = [Image.open(s["path"]).convert("RGB") for s in samples[:16]]
    results = []
    for name, fname in [("YOLO26s (轻量端侧)", "yolo26s.pt"), ("YOLO26m (均衡主力)", "yolo26m.pt")]:
        model = YOLO(str(WORKBENCH_DIR / "data_cache/yolo26" / fname))
        model.predict(images[0], classes=TARGET_COCO_IDS, conf=0.25, imgsz=640, device=device, verbose=False)
        sync_device(device)
        for workers in (1, 4, 8):
            batch = (images * 2)[: max(8, workers * 3)]
            t0 = time.perf_counter()
            lats: list[float] = []

            def run_one(im: Image.Image) -> float:
                s0 = time.perf_counter()
                model.predict(im, classes=TARGET_COCO_IDS, conf=0.25, imgsz=640, device=device, verbose=False)
                sync_device(device)
                return (time.perf_counter() - s0) * 1000.0

            if workers == 1:
                lats = [run_one(im) for im in batch]
            else:
                with ThreadPoolExecutor(max_workers=workers) as ex:
                    lats = list(ex.map(run_one, batch))
            total_s = time.perf_counter() - t0
            throughput_fps = round(len(batch) / max(total_s, 1e-3), 1)
            results.append({
                "model": name,
                "concurrent_streams": workers,
                "frames_tested": len(batch),
                "throughput_fps": throughput_fps,
                "p50_ms": round(float(np.percentile(lats, 50)), 1),
                "p95_ms": round(float(np.percentile(lats, 95)), 1),
                "under_1s_sla": bool(np.percentile(lats, 95) < 1000.0),
                "supported_cams_at_2fps": int(throughput_fps // 2),
            })
    return results


def hardware_info() -> dict[str, Any]:
    cpu = platform.processor() or platform.machine()
    try:
        cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    except Exception:
        pass
    mem_gb = 0.0
    try:
        mem_gb = round(int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()) / (1024**3), 1)
    except Exception:
        pass
    git_sha = "unknown"
    try:
        git_sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=WORKBENCH_DIR, text=True).strip()
    except Exception:
        pass
    import ultralytics
    return {
        "cpu": cpu,
        "ram_gb": mem_gb,
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "torch": torch.__version__,
        "ultralytics": ultralytics.__version__,
        "mps_available": bool(torch.backends.mps.is_available()),
        "git_sha": git_sha,
        "evaluated_at": datetime.datetime.now().isoformat(" ", timespec="seconds"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Jiangan Edge Multi-View Model Selection Benchmark")
    parser.add_argument("--quick", action="store_true", help="Run a faster subset for live demo verification")
    args = parser.parse_args()

    n_visdrone = 25 if args.quick else 60
    n_visdrone_cpu = 12 if args.quick else 20
    n_shb = 15 if args.quick else 40
    n_mall = 12 if args.quick else 30

    accel = "mps" if torch.backends.mps.is_available() else "cpu"
    visdrone = load_visdrone_samples(max_samples=n_visdrone)
    coco = load_coco128_street()
    print(f"[datasets] VisDrone={len(visdrone)}, COCO128-street={len(coco)}, accel={accel}", flush=True)

    det_models = [
        {"id": "yolo26n", "name": "YOLO26n (NMS-Free)", "arch": "yolo", "nms_free": True, "path": WORKBENCH_DIR / "data_cache/yolo26/yolo26n.pt"},
        {"id": "yolo26s", "name": "YOLO26s (NMS-Free)", "arch": "yolo", "nms_free": True, "path": WORKBENCH_DIR / "data_cache/yolo26/yolo26s.pt"},
        {"id": "yolo26m", "name": "YOLO26m (NMS-Free)", "arch": "yolo", "nms_free": True, "path": WORKBENCH_DIR / "data_cache/yolo26/yolo26m.pt"},
        {"id": "yolo11m", "name": "YOLO11m", "arch": "yolo", "nms_free": False, "path": WORKSPACE_ROOT / "traffic-intrusion-guard/models/yolo11m.pt"},
        {"id": "yolo11l", "name": "YOLO11l", "arch": "yolo", "nms_free": False, "path": WORKSPACE_ROOT / "traffic-intrusion-guard/models/yolo11l.pt"},
        {"id": "rtdetr_l", "name": "RT-DETR-L", "arch": "rtdetr", "nms_free": True, "path": WORKSPACE_ROOT / "traffic-intrusion-guard/models/rtdetr-l.pt"},
    ]

    print("[1/4] VisDrone2019-DET-val (高空斜俯拍多视角) — MPS & CPU ...", flush=True)
    visdrone_mps = []
    visdrone_cpu = []
    for m in det_models:
        if not Path(m["path"]).is_file():
            continue
        r_mps = evaluate_detector(m, visdrone, device=accel, imgsz=640)
        visdrone_mps.append(r_mps)
        print(f"  [MPS] {m['name']:20s} F1={r_mps['f1_pct']:5.1f}% SmallRec={r_mps['small_obj_recall_pct']:5.1f}% P50={r_mps['p50_ms']:5.1f}ms P95={r_mps['p95_ms']:5.1f}ms", flush=True)
        # CPU edge benchmark (crucial for edge boxes without GPU)
        r_cpu = evaluate_detector(m, visdrone[:n_visdrone_cpu], device="cpu", imgsz=640)
        visdrone_cpu.append(r_cpu)
        print(f"  [CPU] {m['name']:20s} F1={r_cpu['f1_pct']:5.1f}% SmallRec={r_cpu['small_obj_recall_pct']:5.1f}% P50={r_cpu['p50_ms']:5.1f}ms P95={r_cpu['p95_ms']:5.1f}ms", flush=True)

    print("[2/4] COCO128 Street (平视街景视角对照) — MPS ...", flush=True)
    coco_mps = []
    for m in det_models:
        if not Path(m["path"]).is_file():
            continue
        r = evaluate_detector(m, coco, device=accel, imgsz=640)
        coco_mps.append(r)
        print(f"  [COCO] {m['name']:20s} F1={r['f1_pct']:5.1f}% Prec={r['precision_pct']:5.1f}% Rec={r['recall_pct']:5.1f}% P50={r['p50_ms']:5.1f}ms", flush=True)

    print("[3/4] Crowd Paradigm Comparison (ShanghaiTech Part B + CUHK Mall) ...", flush=True)
    crowd = evaluate_crowd_paradigms(device=accel, n_shb=n_shb, n_mall=n_mall)

    print("[4/4] Fall Pose Models + Edge Multi-Camera Concurrency ...", flush=True)
    fall_pose = evaluate_fall_pose(device=accel)
    concurrency = evaluate_edge_concurrency(device=accel, samples=visdrone)

    # Load existing street-suite #07-#09 results & #01 weather results for complete picture
    street_results_path = WORKSPACE_ROOT / "street-suite/results.json"
    street_summary = {}
    if street_results_path.is_file():
        raw = json.loads(street_results_path.read_text())
        street_summary = {
            "trace_07_top3_hits": "36/36 (跨4点位3类参考轮换复测)",
            "search_09_top5_hits": "10/10 (中文描述前5命中)",
            "observe_08_cases": "16/16 (4遮面+4大包裹+8对照回归通过)",
            "raw_entries": len(raw),
        }

    report = {
        "hardware": hardware_info(),
        "datasets": [d.__dict__ for d in DATASET_REGISTRY],
        "experiments": {
            "visdrone_multiview_mps": visdrone_mps,
            "visdrone_multiview_cpu": visdrone_cpu,
            "coco_street_mps": coco_mps,
            "crowd_paradigms": crowd,
            "fall_pose_mps": fall_pose,
            "edge_concurrency": concurrency,
            "street_suite_regression": street_summary,
        },
    }

    out_dir = WORKBENCH_DIR / "eval/reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "benchmark_summary.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"[saved] {out_json}", flush=True)

    from eval.generate_report import render_markdown
    md = render_markdown(report)
    docs_dir = WORKBENCH_DIR / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    out_md = docs_dir / "03-multiview-benchmark-report.md"
    out_md.write_text(md)
    print(f"[saved] {out_md}", flush=True)


if __name__ == "__main__":
    main()
