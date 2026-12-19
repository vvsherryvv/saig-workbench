# 04 · 端侧内网部署与甲方运维手册

## 1. 面向公安局甲方的端侧硬件选型对照

基于 `eval/run_benchmarks.py` 的真实端侧吞吐数据（详见 [03-multiview-benchmark-report.md](03-multiview-benchmark-report.md)），针对不同派出所/街区汇聚点位规模，给出三档标准化硬件配置：

| 部署档位 | 推荐端侧硬件 | 推理后端 | 单节点建议承载（2 FPS 抽帧） | 适用场景 |
| :--- | :--- | :--- | :---: | :--- |
| **标准演示/轻型街区盒** | Apple Silicon M1/M2/M3/M4（16–32 GB 统一内存） | PyTorch MPS（已实测） | **8–16 路**（YOLO26s/m 混合） | 单片区示范部署、现场离线验收 |
| **公安前端边缘计算盒** | NVIDIA Jetson Orin NX 16 GB（25W 低功耗） | TensorRT FP16/INT8（YOLO26 无 DFL 量化友好） | **12–24 路**（1080p 硬解 + 2 FPS） | 街区电杆汇聚箱、景区治安亭 |
| **内网无卡工控机（纯 CPU）** | x86_64 8 核 CPU + 16 GB RAM（无独立 GPU） | ONNX Runtime / OpenVINO CPU（YOLO26n/s） | **4–8 路**（单图 < 100 ms） | 已有老旧派出所机房利旧部署 |

> **路数换算原则**：工程上按 `最大路数 = floor((1000 / P95_ms) × 0.70 / 抽帧FPS)` 计算，硬性预留 **30% 算力冗余**给 RTSP 解码、热力图绘制与 SQLite 落盘，防止节假日高峰期尾延迟雪崩。

---

## 2. 离线部署方式

### 方式 A：本机一键启动（macOS / Linux 离线环境）
```bash
cd workbench
make up          # 启动统一网关 :8000 并自动托管拉起 #01–#09 本地引擎
make health      # 检查 10/10 模块在线状态
make telemetry   # 查看端侧实时延迟与各进程内存占用
```

### 方式 B：Docker Compose 内网容器化编排（见 `docker-compose.yml`）
- 默认采用**隔离内网桥接（`internal: true`）**，从网络层阻断外网访问；
- 模型权重目录以 `:ro` 只读卷挂载，避免运行时被篡改；
- 统一通过 `8000` 端口暴露本机回环网关 `127.0.0.1:8000`。

```bash
# 在内网/断网机房部署
docker compose up -d
docker compose ps
```

---

## 3. 安全与合规审计清单（交付验收必检）

| 序号 | 审计项 | 实现机制 | 验证方式 |
| :---: | :--- | :--- | :--- |
| 1 | **禁止外网数据外泄** | 全栈 `ULTRALYTICS_OFFLINE=1`，无外部 CDN，网关仅绑 `127.0.0.1` + 校验 `Host/Origin` | 断网拔线实测 + `docker-compose.yml` `internal: true` |
| 2 | **零人脸/号牌识别** | `#01` 仅密度回归、`#03` 截图头部高斯打码、`#07` 衣物模式仅用躯干 HSV 直方图 | 代码审计 + `/api/status` 合规字段断言 |
| 3 | **人工复核状态机防绕过** | SQLite `BEGIN IMMEDIATE` 事务强校验，未「确认」禁止「已处置」，防重复送交 | `python3 workbench/test_review.py` |
| 4 | **Excel 导出防公式注入** | [excel.py](../excel.py) 全单元格强制 `inlineStr` + XML 转义，杜绝 `=cmd` 类注入 | `test_review.py` 含 `=2+3` 用例验证 |
| 5 | **运行可观测性** | 网关输出结构化 `local/gateway.jsonl` + `GET /api/telemetry` 实时监控 P50/P95 与 RSS 内存 | 打开工作台「工程评测与端侧监控」页签 |

---

## 4. 常见排障

- **某个模块显示未就绪**：查看 `workbench/local/<1..7>.log`，确认对应子目录 `.venv` 与 `models/` 完整，等待 10–15 秒首次模型预热后刷新。
- **重置/重启工作台（macOS launchctl）**：
  ```bash
  launchctl remove local.jiangan.workbench
  launchctl submit -l local.jiangan.workbench -- /bin/bash "$(pwd)/workbench/start.sh"
  ```
