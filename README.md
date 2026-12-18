# 江岸视界 · #01 至 #10 统一工作台

在 workbench 目录双击「启动江岸工作台.command」，或在 workbench 目录运行 bash start.sh 后打开 http://127.0.0.1:8000/ 。日常使用请固定这个地址。

需要本机已安装好的前六题以及 street-suite，与 workbench 放在同一级目录。工作台自身只使用 Python 3.10+ 标准库。现有服务可直接复用。启动时若有服务未运行，将调用对应目录的 start.sh。等待模型预热后可点击重载模块。界面在线状态依据页面响应，不能代表模型准确性或推理耗时。

![工作台首页](screenshots/home.png)

## 安装模块

工作台发布包仅含统一界面与复核服务。使用仓库源码时，请将仓库文件夹命名为 workbench。将下面各项目放在与 workbench 同一级的目录，目录名使用下列链接文字中的英文名称。逐题按各项目说明安装权重和依赖并测试可独立启动。双击入口适用于 macOS。

- [#01 crowd-risk-guard](https://github.com/vvsherryvv/saig-01-crowd-risk-guard)
- [#02 traffic-intrusion-guard](https://github.com/vvsherryvv/saig-02-traffic-intrusion-guard)
- [#03 fall-detection-guard](https://github.com/vvsherryvv/saig-03-fall-detection-guard)
- [#04 conflict-guard](https://github.com/vvsherryvv/saig-04-conflict-guard)
- [#05 gathering-guard](https://github.com/vvsherryvv/saig-05-gathering-guard)
- [#06 blade-guard](https://github.com/vvsherryvv/saig-06-blade-guard)
- [#07–#10 street-suite 完整离线包](https://github.com/vvsherryvv/saig-07-trace-guard/releases/tag/v1.1.0)

## 演示

1. 首页选题，左侧菜单切换。切换保留已打开页面，整个浏览器刷新会重置各模块的临时状态。左上角按钮可折叠菜单。
2. 在「共用图片」选择一张经授权的静态图。进入目标模块，再打开共用图片，点击使用。跨点位检索须先选择衣物或物品模式，衣物需对齐取样框。一句话查图可把共用图按时间点位加入图库。多图、连续时序与原有参数仍从模块内部操作。
3. 点击「送交复核」，检查预览，选择点位，样图演练请在备注中注明。候选检索可指定要送交的图片。复核库保存的是当前画面的 JPEG 快照和摘要，时间为人工送交时刻，不是拍摄时刻。复核库与各题原有的独立台账分开，不自动导入。
4. 从左侧进入 #10，点击地图或列表，核实后填写席位代号和依据，选择确认、误报或已处置。点击值班日报下载当日记录，切换日期可查看历史。顶部「复核台」快捷按钮只显示待复核项。原版模拟演练在 #10 右上角，数据独立。
5. 工作台监听本机回环地址，复核记录与图片保存在 workbench/local/records.db，未加密，需在可信电脑上妥善保管。共用图片在页面内存中，移除共用图片不会删除已送交的记录或已导入的副本。禁止使用真实监控图，不识别人脸和身份，不自动定性与处置。

## 服务对应

|模块|原服务端口|项目目录|
|---|---|---|
|01 客流|8010|crowd-risk-guard|
|02 车辆|8020|traffic-intrusion-guard|
|03 跌倒|8030|fall-detection-guard|
|04 冲突|8040|conflict-guard|
|05 聚集|8050|gathering-guard|
|06 刀具|8060|blade-guard|
|07–09 检索与观察、10 模拟|8070|street-suite|
|统一复核与总览|8000|workbench|

原服务端口、模型和原目录保持独立。停止双击启动的工作台可执行 launchctl remove local.jiangan.workbench 。不会主动关闭之前已在运行的独立服务。

## 复核台升级

- 送交时可录入抓拍时间。#07 和 #09 自动读取候选的点位和日期时间，#07 排除参考图。请核对导入时填写的时间，系统不从图像推断拍摄时间。
- 同日、同模块、点位、抓拍时间及相同 JPEG 内容的重复送交会被阻止。图片经过重编码或画面变化后可能不再命中。必须先确认才能标记已处置，误报或已处置后的纠正需重新记录依据。
- 大屏支持按小时观察送交量、查看九类占比、误报占已复核记录比例和平均首次复核时长。列表反映当前状态。历史日报按截至所选日期的操作记录重建，支持文本、Excel 和浏览器打印另存 PDF。数据可回溯但不具备防篡改能力。
- 在 workbench 下执行 `python3 test_review.py` 可用临时数据库验证去重、状态、跨日写入和 Excel 结构，不接触工作台正式台账。
