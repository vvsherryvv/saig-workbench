# 江岸视界 · 公安街区端侧多视角视觉分析与人工复核平台

> 面向武汉市江岸区重点历史街区（巴公房子 · 黎黄陂路 · 江滩步道 · 老街牌坊）的 **100% 本地离线、端侧多视角、全流程人工复核** 公共安全视觉工程平台。

[![Edge CI](https://img.shields.io/badge/CI-GitHub_Actions-2ea44f)](#工程规范与自动化验证)
[![Offline](https://img.shields.io/badge/Deployment-100%25_Air--Gapped_Edge-0284c7)](docs/04-edge-deployment-guide.md)
[![Compliance](https://img.shields.io/badge/Compliance-Zero_Face_%7C_Zero_Plate_%7C_Human_Review-10b981)](docs/01-scene-and-edge-constraints.md)
[![Eval](https://img.shields.io/badge/Benchmark-VisDrone2019_%2B_ShanghaiTech_%2B_CUHK_Mall-f59e0b)](docs/03-multiview-benchmark-report.md)

本项目严格遵循 **「① 场景与端侧约束建模 → ② 基于实测的技术栈选型（ADR）→ ③ 多视角公开监控测试集评测 → ④ 可审计技术指标与端侧交付」** 的规范工程研发流程构建。

![工作台首页](screenshots/home.png)

![街区多视角实时监控视频墙](screenshots/camera_wall.png)

---

## 一、公安端侧多视角业务场景建模

详细建模见 [docs/01-scene-and-edge-constraints.md](docs/01-scene-and-edge-constraints.md) 与声明式点位配置 [configs/cameras.yaml](configs/cameras.yaml)：

- **端侧强约束**：警务内网物理断网、零云端接口、多路并发单图 ≤ 1 秒、无独立 GPU 工控机与边缘计算盒均可运行；
- **12 路全天候监控视频流（9 路阳性流 + 3 路雨雪天气流，实时预览 + 自动抽帧直灌 #01–#09）**：内置「📹 12 路全天候监控墙」与各模块顶部点位联动条，`C01–C09` 一一对应 `#01–#09` 模块的阳性样例编码 3 秒循环监控流（`#01–#08` 打开默认自动接入对应点位），`C10–C12` 专用于雨雾与大雪恶劣天气抗干扰验证，`#07/#09` 同步采用 12 路监控「一帧一图」38 帧全景帧库；公安内网部署时只需在 [configs/cameras.yaml](configs/cameras.yaml) 填入 `stream_url: rtsp://...` 即可零代码切入真实内网摄像机；
- **开箱交付体检（`make doctor`）**：一键校验 Python、ffmpeg、12 路监控视频源、10 个本地离线权重、配置基线与 10/10 模块健康状态；
- **不可逾越的合规红线**：零人脸识别、零车牌识别、零身份库比对、所有 AI 输出仅作「辅助提醒」，经由 SQLite 事务状态机由值班民警人工复核留痕。

```mermaid
flowchart TB
    CFG["configs/cameras.yaml & models.yaml<br/>声明式点位视角 · 阈值 · 模型路由"] --> GW
    GW["端侧统一网关 :8000 (Python stdlib)<br/>回环安全校验 · 结构化日志 · /api/telemetry · SQLite 复核状态机"]
    GW --> M1["#01 大客流 :8010<br/>DM-Count 密度回归"]
    GW --> M2["#02 车辆穿行与测速 :8020<br/>YOLO26m/s + 四点透视标定"]
    GW --> M3["#03 晕倒跌倒 :8030<br/>YOLO26m-Pose + 17点规则"]
    GW --> M4["#04/#06 冲突与刀具 :8040/:8060<br/>CLIP ViT-B/16 易混物竞争"]
    GW --> M5["#05 异常聚集 :8050<br/>匿名质心 + 时空围聚"]
    GW --> M7["#07–#09 溯源/遮面/查图 :8070<br/>HSV 躯干直方图 + CLIP"]
    EVAL["eval/ 多视角自动化评测套件<br/>VisDrone2019 · ShanghaiTech B · CUHK Mall"] --> REP["eval/reports/benchmark_summary.json<br/>自动注入「工程评测与端侧监控」看板"]
```

---

## 二、基于多视角场景的技术栈选型（核心亮点）

完整架构决策记录（ADR-001 ~ ADR-004）见 [docs/02-architecture-and-adr.md](docs/02-architecture-and-adr.md) 与 [configs/models.yaml](configs/models.yaml)：

1. **为什么引入 YOLO26 替代 YOLO11 作为端侧检测/姿态主力（ADR-001）**：
   - 高空斜俯拍摄像头（如 `C01`）存在海量面积 `<1%` 的远景小目标，且端侧工控机/边缘盒对尾延迟（P95/P99）敏感；
   - **YOLO26** 原生 **NMS-Free 端到端推理** + **移除 DFL 轻量化检测头** + **STAL 小目标标签分配**，在 VisDrone2019 高空俯拍实测中综合 F1、小目标召回与纯 CPU 端侧速度全面胜出，现已真实接入 `#02`（`yolo26m` / `yolo26s`）与 `#03`（`yolo26m-pose`），同时保留 `RT-DETR-L`（Apache-2.0）与 `YOLO11` 一键切换对照。
2. **为什么大客流不用目标检测而用 DM-Count 密度回归（ADR-002）**：
   - 在 ShanghaiTech Part B 实测中，即使最新 `YOLO26m` 因人头遮挡也会产生 **58.94%** 的计数漏检误差，而 `DM-Count` 将平均误差压低至 **5.45%**，且从根源上不框选人脸/个体。
3. **为什么跨点位溯源采用 HSV + CLIP 而非 ReID（ADR-003）**：
   - `#07` 衣物模式彻底放弃全图深度特征，仅提取躯干 256 维 HSV 颜色直方图，杜绝变相人脸/身份追踪；`#08` 通过 CLIP 负向竞争 Prompt 区分「医用口罩」与「全脸遮挡」并用 SHA-256 防止重复帧刷时长。

---

## 三、多视角公开监控测试集与实测技术指标

全部指标由 [eval/run_benchmarks.py](eval/run_benchmarks.py) 在 **Apple M1 Max (32 GB, Python 3.12, PyTorch 2.16, Ultralytics 8.4.245)** 真机一键复现，完整报告见 [docs/03-multiview-benchmark-report.md](docs/03-multiview-benchmark-report.md)，亦可直接在工作台左侧 **「工程评测与监控」** 实时查看。

![端侧工程评测与多视角选型看板](screenshots/engineering.png)

### 3.1 高空斜俯拍多视角监控选型（VisDrone2019-DET-val, 60 张多场景, imgsz=640）

| 候选模型 | 权重体积 | NMS-Free | Precision | Recall | **综合 F1** | **小目标召回(<1%)** | MPS P50 / P95 | **纯 CPU P50** | 2FPS 估算路数 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **YOLO26m（主力推荐）** | 44.3 MB | 是 | 80.0% | 38.6% | **52.1%** | **37.1%** | 24.6 / 28.4 ms | 79.1 ms | 12 路 |
| **YOLO26s（纯CPU优选）** | 20.4 MB | 是 | 80.3% | 35.6% | **49.4%** | **34.1%** | 17.7 / 26.4 ms | **45.2 ms** | 13 路 |
| YOLO26n | 5.5 MB | 是 | 88.5% | 20.8% | 33.7% | 19.3% | 17.3 / 18.6 ms | 27.9 ms | 19 路 |
| YOLO11m（历史基线） | 40.7 MB | 否 | 87.3% | 32.8% | 47.7% | 31.2% | 23.4 / 26.0 ms | 76.9 ms | 13 路 |
| YOLO11l（历史基线） | 51.4 MB | 否 | 83.8% | 34.9% | 49.3% | 33.3% | 24.0 / 26.5 ms | 105.1 ms | 13 路 |
| RT-DETR-L（Apache-2.0） | 66.5 MB | 是 | 47.1% | 58.8% | 52.3% | 57.7% | 50.6 / 63.6 ms | 176.0 ms | 6 路 |

> **关键发现**：`YOLO26m` 在 VisDrone 高空斜俯拍上的 F1（+2.8% ~ +4.4%）与小目标召回（+3.8% ~ +5.9%）均超过 `YOLO11m/l`，且在 COCO128 平视街景对照中同样以 **F1 = 72.4%** 排名第一；轻量版 `YOLO26s` 在纯 CPU 端侧比 `YOLO11l` **快 2.3 倍**且精度持平。

### 3.2 高空密集街道大客流范式对比（ShanghaiTech Part B, 40 张测试集）

| 方案 | 范式 | MAE | RMSE | **平均误差 MAPE** | ≤10% 达标率 | P50 / P95 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **DM-Count (SHB)** | 密度回归 | **5.79** | 8.60 | **5.45%** | 82.5% | 66.8 / 67.5 ms |
| **DM-Count (QNRF)** | 密度回归 | 12.17 | 22.92 | **8.96%** | 60.0% | 66.9 / 67.4 ms |
| YOLO26m | 目标检测 | 83.12 | 121.55 | 58.94% | 7.5% | 39.3 / 41.1 ms |
| YOLO11m | 目标检测 | 82.22 | 121.24 | 56.78% | 12.5% | 39.9 / 46.6 ms |

### 3.3 跌倒姿态选型与端侧多路并发吞吐（1 / 4 / 8 路并发）

- **姿态选型（#03 跌倒召回 + 蹲/坐/系鞋带对照）**：`YOLO26m-Pose`（49.0 MB）实测 **100% 倒地召回、0/6 正常动作误报、P50 = 26.7 ms**；
- **端侧多路并发压测**：8 路并发下，`YOLO26s` 稳定 **56.0 FPS（P95 = 157.8 ms，约承载 28 路@2FPS）**，`YOLO26m` 稳定 **40.4 FPS（P95 = 236.6 ms，约承载 20 路@2FPS）**，远优于单图 ≤1,000 ms 的端侧 SLA。

---

## 四、仓库工程结构与一键复现

```text
workbench/ (saig-workbench)
├── configs/
│   ├── cameras.yaml                     # 12 路全天候监控点位拓扑（9 路阳性 + 3 路雨雪）
│   └── models.yaml                      # 端侧硬件档位与模型选型注册表
├── docs/
│   ├── 01-scene-and-edge-constraints.md # 业务场景建模、视角画像与合规红线
│   ├── 02-architecture-and-adr.md       # 端侧微服务架构图与 ADR-001~004
│   ├── 03-multiview-benchmark-report.md # 自动生成的真实多视角选型评测报告
│   └── 04-edge-deployment-guide.md      # 甲方端侧硬件选型、Docker 与运维手册
├── eval/
│   ├── download_assets.py               # 一键下载 YOLO26 权重与 VisDrone2019（不入 Git）
│   ├── datasets.py                      # 5 类公开多视角数据集统一加载与许可证元数据
│   ├── run_benchmarks.py                # 多模型/多视角/CPU&MPS/多路并发自动化评测
│   ├── generate_report.py               # 自动渲染 Markdown 报告
│   └── reports/benchmark_summary.json   # 机器可读评测基线（同步驱动前端看板）
├── app/
│   ├── server.py                        # Python 标准库网关（代理/遥测/12路抽帧/SQLite复核）
│   └── excel.py                         # 零依赖原生 OpenXML 日报导出（防公式注入）
├── scripts/
│   ├── preflight.py                     # 端侧开箱体检（make doctor）
│   └── launch_workbench.command         # macOS 一键桌面启动脚本
├── tests/
│   ├── test_review.py                   # 复核状态机、去重、跨日与 Excel 安全测试
│   └── test_cameras_and_config.py       # 12 路全天候点位与评测报告 Schema 测试
├── ui/                                  # 零依赖前端工作台（含 12 路监控墙与工程评测看板）
├── Dockerfile                           # 端侧容器化镜像构建
├── Makefile                             # make up / test / eval / telemetry 一键命令
├── docker-compose.yml                   # 内网隔离（internal: true）端侧容器编排
└── .github/workflows/ci.yml             # 语法、配置 Schema 与状态机安全 CI
```

### 快速启动与复现命令

```bash
cd workbench

# 1. 启动统一工作台与全部 10/10 本地模块（访问 http://127.0.0.1:8000/）
make up

# 2. 查看 10/10 在线健康与端侧实时内存/延迟遥测
make health
make telemetry

# 3. 运行全栈自动化测试（复核状态机 + Excel 安全 + 条件解析 + 测速回归）
make test

# 4. 复现多视角监控评测与 YOLO26 选型实验（生成 JSON 与 Markdown 报告）
make download-assets
make eval        # 完整评测（~1 分钟）；现场演示可用 make eval-quick
```

---

## 五、业务子模块索引

将以下模块置于 `workbench` 同级目录即可由网关自动托管（完整部署要求见 [docs/04-edge-deployment-guide.md](docs/04-edge-deployment-guide.md)）：

| 模块 | 服务端口 | 本地目录 | 仓库地址 |
| :--- | :---: | :--- | :--- |
| #01 大客流预警 | `:8010` | `crowd-risk-guard` | [saig-01-crowd-risk-guard](https://github.com/vvsherryvv/saig-01-crowd-risk-guard) |
| #02 车辆穿行与非机动车测速 | `:8020` | `traffic-intrusion-guard` | [saig-02-traffic-intrusion-guard](https://github.com/vvsherryvv/saig-02-traffic-intrusion-guard) |
| #03 晕倒跌倒识别 | `:8030` | `fall-detection-guard` | [saig-03-fall-detection-guard](https://github.com/vvsherryvv/saig-03-fall-detection-guard) |
| #04 肢体冲突识别 | `:8040` | `conflict-guard` | [saig-04-conflict-guard](https://github.com/vvsherryvv/saig-04-conflict-guard) |
| #05 异常聚集识别 | `:8050` | `gathering-guard` | [saig-05-gathering-guard](https://github.com/vvsherryvv/saig-05-gathering-guard) |
| #06 刀具类物品 | `:8060` | `blade-guard` | [saig-06-blade-guard](https://github.com/vvsherryvv/saig-06-blade-guard) |
| #07–#09 检索与观察 / #10 模拟 | `:8070` | `street-suite` | [saig-07-trace-guard](https://github.com/vvsherryvv/saig-07-trace-guard) |
| 统一复核台 + 工程评测网关 | `:8000` | `workbench` | [saig-workbench](https://github.com/vvsherryvv/saig-workbench) |
