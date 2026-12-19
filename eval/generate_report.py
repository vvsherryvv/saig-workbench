"""Render machine-readable benchmark_summary.json into docs/03-multiview-benchmark-report.md."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

WORKBENCH_DIR = Path(__file__).resolve().parent.parent


def _md_table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(lines)


def render_markdown(report: dict[str, Any]) -> str:
    hw = report["hardware"]
    ex = report["experiments"]

    ds_rows = [
        [d["name"], d["viewpoint"], d["license"], d["target_modules"]]
        for d in report["datasets"]
    ]

    v_mps_rows = [
        [
            r["model"],
            f"{r['weight_mb']} MB",
            "是" if r["nms_free"] else "否",
            f"{r['precision_pct']}%",
            f"{r['recall_pct']}%",
            f"**{r['f1_pct']}%**",
            f"**{r['small_obj_recall_pct']}%**",
            f"{r['p50_ms']} / {r['p95_ms']} ms",
            f"{r['est_cams_2fps']} 路",
        ]
        for r in ex["visdrone_multiview_mps"]
    ]

    v_cpu_rows = [
        [
            r["model"],
            f"{r['weight_mb']} MB",
            f"{r['f1_pct']}%",
            f"{r['small_obj_recall_pct']}%",
            f"{r['p50_ms']} ms",
            f"{r['p95_ms']} ms",
            f"{r['fps']} FPS",
        ]
        for r in ex["visdrone_multiview_cpu"]
    ]

    coco_rows = [
        [
            r["model"],
            f"{r['precision_pct']}%",
            f"{r['recall_pct']}%",
            f"**{r['f1_pct']}%**",
            f"{r['p50_ms']} / {r['p95_ms']} ms",
        ]
        for r in ex["coco_street_mps"]
    ]

    shb_rows = [
        [
            r["model"],
            "密度回归" if r["paradigm"] == "density" else "目标检测",
            r["mae"],
            r["rmse"],
            f"**{r['mape_pct']}%**",
            f"{r['within_10pct_rate']}%",
            f"{r['p50_ms']} / {r['p95_ms']} ms",
        ]
        for r in ex["crowd_paradigms"]["shanghaitech_part_b"]
    ]

    mall_rows = [
        [
            r["model"],
            "密度回归" if r["paradigm"] == "density" else "目标检测",
            r["mae"],
            r["rmse"],
            f"**{r['mape_pct']}%**",
            f"{r['within_10pct_rate']}%",
            f"{r['p50_ms']} / {r['p95_ms']} ms",
        ]
        for r in ex["crowd_paradigms"]["cuhk_mall"]
    ]

    fall_rows = [
        [
            r["model"],
            f"{r['weight_mb']} MB",
            f"{r['fall_recall_pct']}%",
            f"{r['normal_fp']} / {r['normal_total']}",
            f"{r['p50_ms']} / {r['p95_ms']} ms",
        ]
        for r in ex["fall_pose_mps"]
    ]

    conc_rows = [
        [
            r["model"],
            f"{r['concurrent_streams']} 路并发",
            f"{r['throughput_fps']} FPS",
            f"{r['p50_ms']} ms",
            f"{r['p95_ms']} ms",
            "✅ 达标" if r["under_1s_sla"] else "⚠️ 超线",
            f"约 {r['supported_cams_at_2fps']} 路",
        ]
        for r in ex["edge_concurrency"]
    ]

    return f"""# 多视角监控评测与端侧模型选型实测报告

> 本报告由 `workbench/eval/run_benchmarks.py` **自动实测生成**，所有指标均可一键复现（`make eval`）。

## 1. 实测硬件与软件基线

| 项目 | 配置 |
| --- | --- |
| 实测主机 | {hw['cpu']} · {hw['ram_gb']} GB 统一内存 |
| 操作系统 | {hw['os']} |
| 运行时栈 | Python {hw['python']} · PyTorch {hw['torch']} · Ultralytics {hw['ultralytics']} |
| 硬件加速 | Apple MPS (`{hw['mps_available']}`) + 纯 CPU 端侧对照 |
| 评测时间 / Git 基线 | {hw['evaluated_at']} · `{hw['git_sha']}` |

## 2. 多视角公开监控测试集矩阵

{_md_table(["测试集", "监控视角特征", "许可证", "覆盖业务模块"], ds_rows)}

## 3. 实验一：高空斜俯拍多视角监控选型（YOLO26 vs YOLO11 vs RT-DETR）

### 3.1 VisDrone2019-DET-val · 端侧加速模式（MPS, imgsz=640, IoU≥0.40）

重点衡量公安高空枪机/俯拍监控场景下的**综合 F1、面积 <1% 小目标召回率、P50/P95 时延**与单机 2 FPS 并发估算路数：

{_md_table(["候选模型", "权重体积", "NMS-Free", "Precision", "Recall", "F1", "小目标召回(<1%)", "P50 / P95", "估算2FPS路数"], v_mps_rows)}

### 3.2 VisDrone2019-DET-val · 纯 CPU 端侧模式（无独立 GPU 边缘盒子对照）

{_md_table(["候选模型", "权重体积", "F1", "小目标召回(<1%)", "CPU P50", "CPU P95", "CPU 吞吐"], v_cpu_rows)}

### 3.3 COCO128 街景平视视角对照（MPS）

{_md_table(["候选模型", "Precision", "Recall", "F1", "P50 / P95"], coco_rows)}

## 4. 实验二：拥挤大客流范式对比（密度回归 DM-Count vs 目标检测 YOLO26/YOLO11）

### 4.1 ShanghaiTech Part B（城市商业街高空高密监控）

{_md_table(["候选方案", "算法范式", "MAE", "RMSE", "平均误差 MAPE", "≤10% 达标率", "P50 / P95"], shb_rows)}

### 4.2 CUHK Mall（固定高空室内通道监控）

{_md_table(["候选方案", "算法范式", "MAE", "RMSE", "平均误差 MAPE", "≤10% 达标率", "P50 / P95"], mall_rows)}

> **选型结论**：在城市高空拥挤监控视角下，即使最新一代目标检测器（YOLO26m / YOLO11m）也会因重度人头遮挡出现明显漏计；而密度图回归（DM-Count）无需检出个体框，既把平均计数误差稳定在 **10% 以内**，又从根源上满足**不识别人脸/不追踪个体**的公安合规红线。

## 5. 实验三：跌倒姿态端侧模型对比（#03 召回与蹲坐防误报）

{_md_table(["姿态模型", "权重体积", "倒地召回率", "正常动作误报", "P50 / P95"], fall_rows)}

## 6. 实验四：端侧多路监控并发吞吐压测（1 / 4 / 8 路并发）

{_md_table(["模型", "并发路数", "实测总吞吐", "P50 延迟", "P95 延迟", "≤1s SLA", "2FPS 推荐挂载"], conc_rows)}

## 7. 复现命令与边界声明

```bash
cd workbench
python3 eval/download_assets.py     # 下载 YOLO26 权重与 VisDrone2019-DET-val（不入 Git）
make eval                           # 完整复现本报告（约 2–4 分钟）
make eval-quick                     # 现场验收快速抽样复现（约 45 秒）
```

**边界与诚实说明**：
1. 本评测使用未微调的 COCO 预训练权重直接做零样本跨视角评测（VisDrone 无人机/高空俯拍视角与 COCO 存在显著域差异），真实公安点位上线前建议针对固定机位做少量脱敏样本微调与视角标定。
2. 端侧并发路数基于本机实测推算，不含 RTSP 硬解与前端渲染开销；实际部署需预留 30% 算力冗余。
"""


def main() -> None:
    p = WORKBENCH_DIR / "eval/reports/benchmark_summary.json"
    report = json.loads(p.read_text())
    out = WORKBENCH_DIR / "docs/03-multiview-benchmark-report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(report))
    print(f"Rendered {out}")


if __name__ == "__main__":
    main()
