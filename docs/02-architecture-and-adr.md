# 02 · 系统架构与技术栈选型决策记录（ADR）

## 1. 端侧离线微服务架构

```mermaid
flowchart LR
    CAM["多视角公安监控点位<br/>C01 高空斜俯拍 / C02 广场全景<br/>C03 平视通道 / C04 出入口卡口"] --> GW["统一端侧网关 :8000<br/>Host/Origin 校验 · JSONL 审计日志<br/>/api/telemetry · SQLite 复核状态机"]
    CFG["configs/cameras.yaml<br/>configs/models.yaml"] -.声明式加载.-> GW
    GW --> S1["#01 :8010<br/>DM-Count 密度回归"]
    GW --> S2["#02 :8020<br/>YOLO26m/s + 透视测速"]
    GW --> S3["#03 :8030<br/>YOLO26m-Pose + 17点规则"]
    GW --> S4["#04/#06 :8040/:8060<br/>CLIP ViT-B/16 多类对照"]
    GW --> S5["#05 :8050<br/>匿名质心 + 时空围聚"]
    GW --> S7["#07-#09 :8070<br/>HSV 躯干直方图 + CLIP"]
    GW --> DB[("SQLite 本地复核库<br/>cases / metadata / history")]
```

---

## 2. 架构决策记录（Architecture Decision Records）

### ADR-001：高空斜俯拍监控与端侧检测模型选型（YOLO26 vs YOLO11 vs RT-DETR）
- **背景**：公安街区枪机多架设于 4–8 米电杆或建筑立面，目标在画面中面积常小于 1%，且端侧设备包含无独立 GPU 的派出所工控机与 Jetson 边缘盒。
- **候选方案**：`YOLO26n / YOLO26s / YOLO26m`、`YOLO11m / YOLO11l`、`RT-DETR-L`。
- **实测依据（VisDrone2019-DET-val 60 张多视角高空监控 + COCO128 街景，详见 [03-multiview-benchmark-report.md](03-multiview-benchmark-report.md)）**：
  - **高空斜俯拍（VisDrone）**：`YOLO26m` 综合 **F1 = 52.1%、小目标召回(<1%) = 37.1%、Precision = 80.0%**，全面超越 `YOLO11m`（F1 47.7%，小目标召回 31.2%）与更大体积的 `YOLO11l`（F1 49.3%，小目标召回 33.3%），MPS P50 仅 **24.6 ms**（P95 28.4 ms）；
  - **纯 CPU 端侧**：仅 20.4 MB 的 `YOLO26s` 实测 CPU P50 **45.2 ms**（比 `YOLO11l` 的 105.1 ms **快 2.3 倍**），同时在 VisDrone 上取得 49.4% F1 与 34.1% 小目标召回；
  - **对比 RT-DETR-L**：`RT-DETR-L` 虽召回高（58.8%），但 Precision 偏低（VisDrone 47.1% / COCO128 41.7%，容易带来高误报），且 MPS 慢 2 倍（50.6 ms）、纯 CPU 慢至 176.0 ms。
  - **架构收益**：YOLO26 原生 **End-to-End NMS-Free** 消除拥挤场景下 NMS 尾延迟抖动，**移除 DFL** 后 INT8/FP16 量化导出更友好，**STAL 小目标标签分配**直接匹配高空俯拍视角。
- **决策**：将 **`YOLO26m`** 设为 `#02 车辆穿行` 主力默认模型、**`YOLO26s`** 作为纯 CPU/多路端侧优选、**`YOLO26m-Pose`** 设为 `#03 跌倒识别` 默认姿态模型（实测 100% 倒地召回、0/6 正常动作误报、P50 26.7 ms）；同时保留 `RT-DETR-L`（Apache-2.0 商用许可对照）与 `YOLO11` 一键切换复验。

---

### ADR-002：高密大客流计数范式选型（密度图回归 DM-Count vs 目标检测 YOLO）
- **背景**：节假日巴公房子、黎黄陂路单帧画面可达数百人，头肩重度重叠。
- **实测依据（ShanghaiTech Part B 40 张城市街道监控测试集）**：
  - `DM-Count (SHB)`：**MAE = 5.79、平均误差 MAPE = 5.45%**，≤10% 达标率 **82.5%**，P50 66.8 ms；
  - `DM-Count (QNRF)`：**MAE = 12.17、MAPE = 8.96%**（在 CUHK Mall 跨场景泛化表现更稳，MAE 仅 3.70）；
  - 目标检测计数：`YOLO26m` MAE = **83.12（MAPE 58.94%）**、`YOLO11m` MAE = **82.22（MAPE 56.78%）**——在重度遮挡下严重漏计。
- **决策**：`#01` 坚持 **DM-Count 密度图回归**（提供通用 QNRF 与步行街 SHB 切换），既满足 ≤10% 误差红线，又天然不输出个体框/人脸，完美契合隐私合规。

---

### ADR-003：多点位跨镜检索与异常外观提示选型（HSV + CLIP vs 人脸/ReID）
- **背景**：`#07` 跨点位溯源、`#08` 遮面与包裹、`#09` 一句话查图面临严格的“禁止人脸识别、禁止身份比对”红线。
- **决策**：
  - `#07` **衣物模式彻底放弃全图神经网络特征**，仅对躯干衣物区域提取 **256 维 HSV 颜色直方图（Hellinger 归一化）**，从底层代码确保无法提取面部/身份生物特征；物品模式采用 `75% CLIP + 15% HSV + 10% 饱和度加权色相`；
  - `#08` 采用 **CLIP 多类竞争 Prompt**，显式把「医用外科口罩」作为负向竞争类别与「全脸面具/头套」区分，结合 SHA-256 帧去重 + 躯干颜色连续性（≥0.75）防止重复帧刷停留时长；
  - `#09` 采用前端正则/中文数字时间解析 + 本地 60+ 街区词表 + CLIP 离线向量检索，拒绝否定句以防语义反转，32 张图库检索仅 ~8 ms。

---

### ADR-004：端侧微网关 + SQLite 事务状态机架构
- **背景**：7 个本地推理服务使用不同模型栈与 Python 环境，甲方需要统一入口、可观测运维与可审计人工复核台账。
- **决策**：
  - 统一网关 `workbench/server.py` 仅依赖 **Python 3.10+ 标准库**（零外部依赖），负责进程守护、安全回环代理（`127.0.0.1` + `Host/Origin` 校验）、结构化 JSONL 请求日志与 `/api/telemetry` 实时内存/延迟观测；
  - 复核库采用本地 **SQLite（`BEGIN IMMEDIATE` 事务）** 强制状态机（必须先「确认」才能「已处置」，防重复送交），报表导出用标准库原生拼装 OpenXML `.xlsx` 并强制 `inlineStr` 防止 Excel 公式注入。
