# AEA GUI 自动化实测（computer-use-mcp 驱动）

日期：2026-12-16（初测 16:29；校准 21:30）
目标：不靠 AEA 的 COM 建模接口（它只暴露通用文档/变量壳，见前轮结论），改用桌面操控技能，把 v16 夹点数据自动送进 Aspen Energy Analyzer V14 并读回目标值。

## 快速上手（2026-12-18 最新）

工具在 `tools/`，入口 `aea_synth.py`：

| 命令 | 作用 |
|---|---|
| `python tools/aea_synth.py run ../v16_aea.hch ../aea_v16_streams_r30.xlsx [--import]` | 一条龙：gate → 清旧设计 → Recommend/Solve → 保存 → 重启重算 → 逐设计 verify → ALL PASS |
| `... selftest <hch> <xlsx>` | 健康检查：gate + 窗口/设计 + 逐设计 verify（只读） |
| `... verify <hch> <xlsx> [--design X]` | 单设计三方对账 6 项（目标↔面板↔HX表） |
| `... perf <hch> [--design X] [--json f]` | 读 Performance 面板 20 个数 |
| `... table <hch> [--design X] [--json f]` | 读 Heat Exchangers 表（负荷列等） |
| `... recommend <hch> --splits 3 --designs 2 [--clean]` | 打开 Recommend 对话框 → 设参 → Solve → 等设计节点 |
| `... delete-designs / save / designs / import / utilities / reload` | 删设计 / 保存 / 列设计 / 导 Excel / 公用工程 / 重开丢弃内存改动 |

注意：UI 坐标按 2880×1804、200% DPI、最大化 1:1 标定；**不要在 Worksheet 页乱点单元格**（Tied 列是复选框，点了会改设计；`reload` 可丢弃内存改动回到磁盘版本）。

## 结论

**全自动链路已跑通并与自算管线对表通过（0.01 MW 级）**：

`concepts.exe -hxnet` → `Features → HI Case…` → `Data Transfer from Excel`（喂 `aea_v16_streams.xlsx`）→ 确认提示 → `Targets` 视图 → 在 ΔTmin 框填 5.00 → 读目标 → `Ctrl+Shift+S` 存 `v16_aea.hch`。

关键校准结果（v16，10 段，干净案例无外来流股）：

| ΔTmin | AEA Heating | AEA Cooling | AEA Pinch (Hot/Cold) | 自算 `pinch_auto.py` |
|---|---|---|---|---|
| **5.00 °C** | **6.639e+007 kJ/h = 18.44 MW** | **8.866e+007 kJ/h = 24.63 MW** | **104.7 / 99.7 °C** | 18.441 / 24.629 MW；104.69 / 99.69 °C |
| 10.0 °C（AEA 默认） | ≈6.78e+007 kJ/h ≈ 18.8 MW | ≈9.01e+007 kJ/h ≈ 25.0 MW | 109.7 / 99.7 °C | 旧报告（标 5 K、实为 ±5 移位=10 K）：18.78 / 25.00 MW；109.69 / 99.69 °C |

⇒ 两件事同时钉死：① 自算管线数值正确（AEA 独立复核 18.44/24.63 对 18.441/24.629）；② 旧报告“ΔTmin=5 K”的 18.78/25.00、109.7 °C 实际就是 AEA 默认 **10 K** 口径（旧代码把“热侧 −5、冷侧 +5”误标成 5 K）。AEA 的 ΔTmin 输入在 **Targets 视图左下角**（单位 °C，改后自动重算），默认 10.0 °C。

## 产物

| 文件 | 说明 |
|---|---|
| `v16_aea.hch` | 干净 AEA 案例（10 股 v16 段数据，ΔTmin=5.00 °C 已保存） |
| `aea_v16_streams.xlsx` | 填好的 `Stream_Data_Transfer_Template.xlsx`（10 段：C1_REB / D1_REB / H6_COLD / H4_ACID / K01C_ACID / H6_HOT / D1_COND / H3_LEAN / H2_RICH / H1_PURGE） |
| `aea_targets_dtmin5.png` | Targets 窗口截图（6.639e+007 / 8.866e+007 kJ/h，104.7/99.7 °C，ΔTmin 5.00 C） |
| `aea_composite_curves.png` | 干净案例 Composite Curves 视图（横轴 0–4.5e8 kJ/h，与段表总焓 3.77e8/3.55e8 一致；该图是 AEA 默认 10 K 时截的） |
| `aea_utility_streams.png` | Utility Streams 页 3 条公用工程与自动 Target Load（21:49） |
| `aea_utilities_sufficient.png` | 状态栏 `Hot Sufficient / Cold Sufficient`（21:49） |
| `tools/` | 坐标点击/键盘注入/窗口枚举辅助脚本（物理像素，2880×1800，200% 缩放） |

## 关键坑（实测）

1. **200% DPI**：截图是 2880×1800 物理像素；Python 进程不调 `SetProcessDPIAware()` 会被虚拟化到 1440×900，坐标点不中。鼠标/键盘脚本必须 DPI-aware。
2. **点击要按住**：`mouse_event(down); sleep(0.08~0.15); mouse_event(up)` 才被 AEA 认，瞬发 down+up 无效。
3. **焦点随时被 WorkBuddy 抢走**：每次键盘注入前必须 `SetForegroundWindow(AEA)`；模态/文件对话框要用 `EnumWindows` 抓到它的 HWND 单独置前，否则粘贴/回车会落到 WorkBuddy 窗口。对话框操作（粘路径+回车）要在一个进程里一口气做完，中间不要插入会丢焦点的工具调用。
4. **文件对话框坐标不同**：`Open Excel File` 的文件名框在 (700,912)；`Save Aspen Energy Analyzer Case` 的新版对话框文件名框在 (700,744)。路径必须反斜杠。
5. **剪贴板粘贴网格**：列数必须严格 10 列，否则 “Clipboard object does not fit”/“Types do not match”。
6. **别把样例 crude-Streams 混进同一 Case**：初测曾在同一 Case 再导入 `crude-Streams.xlsx`（弹“existing streams 将覆盖同名”），结果把粗油 40+ 股也并进场景，复合曲线横轴飙到 1.4e9、温度到 360 °C，误以为是单位错。重开新 Case 只导入自己的 xlsx 后，横轴 0–4.5e8、最高温 233 °C，全部对上。**一个 Case 只导一套数据**。
7. **Targets 窗口**：工具栏上 `Data Transfer from Excel`（x≈140）与 `Open Composite Curves View`（x≈186）之间的按钮（x≈165, y=190）是 Targets 视图；`Window` 菜单只能排 MDI 窗口。Targets 无公用工程时会红字 `Insufficient`（未定义 Utility Streams 所致，不影响 Energy Targets/Pinch 数字）。
8. **ΔTmin 的位置**：不在 Options 页（Options 只有 Area Targeting 算法、Multiple Utilities 分配、HTC/Utility 数据库）；在 Targets 页左下角 `ΔTmin [ ] C` 直接改，回车生效。

## 公用工程补齐（21:49 完成，已存入 `v16_aea.hch`）

在 `Utility Streams` 页录入 3 条公用工程（网格 10 列，Name 后第 2 列留空占位、逐行点击 `<empty>` 行粘贴，一次一行）：

| 名称 | 类型 | Inlet T (°C) | Outlet T (°C) | Cost Index | HTC (kJ/h-m²-C) | Target Load（自动） |
|---|---|---|---|---|---|---|
| LPSTEAM | 热 | 125 | 124 | 10 | 5000 | **6.639e+007 kJ/h = 18.44 MW** |
| CW | 冷 | 25 | 35 | 0.5 | 1000 | **6.175e+007 kJ/h = 17.15 MW** |
| REF | 冷 | −70 | −65 | 20 | 500 | **2.691e+007 kJ/h = 7.475 MW** |

- 冷侧两条合计 8.866e+007 kJ/h = **24.63 MW**，正好等于 Cooling 目标；热侧 LPSTEAM 6.639e+007 kJ/h = **18.44 MW**，正好等于 Heating 目标。
- 状态栏由红字 `Hot Insufficient / Cold Insufficient` 变为绿色 **`Hot Sufficient / Cold Sufficient`**（截图 `aea_utilities_sufficient.png`）。
- Target Load 由 AEA 按 GCC 分配自动算出，不是手工填的；Effective Cp / Target Flowrate 留空，AEA 显示 `--`。
- 目标值数字本身（ΔTmin=5 时的 18.44 / 24.63 MW、104.7/99.7 °C）不因公用工程定义而变，变的是“公用工程够不够”的可行性判定。

## 目标/视图（21:56–22:00，ΔTmin=5.00 °C，公用工程充分）

- Targets（Summary，`aea_targets_dtmin5.png`）：Heating 6.639e+007、Cooling 8.866e+007 kJ/h；Pinch 104.7/99.7 °C；Area Targets 逆流 6.2627e+004 m²、1-2 管壳 7.4306e+004 m²；Number of Units Targets：Minimum 12、Minimum for MER 15、Shells 33；Cost Index Targets：Capital 1.317e+007、Operating 3.425e+005、Total Annual 3.425e+005；左下 ΔTmin=5.00 °C，底部 Heating/Cooling 均绿色 Sufficient。
- Utility Targets（`aea_utility_targets.png`）：

| Name | Load (kJ/h) | Cost Index (Cost/s) | Losses | Outlet T (°C) |
|---|---|---|---|---|
| LPSTEAM | 6.639e+007 | 1.844e+005 | 0.0000 | 124.0 |
| CW | 6.175e+007 | 8577 | 0.0000 | 35.0 |
| REF | 2.691e+007 | 1.495e+005 | 0.0000 | −65.0 |

  底部 Heating Target 6.639e+007 kJ/h、Cooling Target 8.866e+007 kJ/h、Operating Cost Index 3.425e+005 Cost/s。
- 视图截图：
  - `aea_composite_curves.png`：Composite Curves（ΔTmin=5）
  - `aea_gcc.png`：Grand Composite Curve（总组合曲线）
  - `aea_utility_composite_curve.png`：Utility Composite Curve（含 125 °C 蒸汽线、35 °C CW、−65 °C 冷剂三条公用工程线）
  - `aea_hen_grid.png`：HEN Design Grid（10 条工艺流股 + 3 条公用工程线，尚未布换热器）
- 工具栏图标已按 HI Case 窗口 rect 相对定位验证：Targets=(dx≈165, dy≈80)、Composite≈186、GCC≈240、Utility Composite≈285、HEN Design Grid≈324（`dx,dy` 为相对 HI Case MDI 窗口左上角的物理像素；2800×1800 下）。

## 尚未做

- HEN 自动设计（Convert to HI Project → 右击 Case → Recommend Designs → Solve）未跑；现在只有 HEN Design Grid 空画布与 Units/Area/Cost 目标（Minimum units 12 / MER 15），没有生成的换热器网络方案。
- 坐标脚本仍是 2880×1800 标定值，未做分辨率自适应（现已用窗口 rect 相对偏移做半自适应，可跨位置/是否最大化工作；绝对像素仍绑定当前 200% DPI）。

## 23:28 HI Project 已转换并保存（agent-desktop 接管）
- 安装 vercel-labs/agent-desktop（skill: desktop-control；npm 用 npmmirror 源装全局包，CLI `agent-desktop status` 正常 v1.4.1）。
- 通过 agent-desktop 语义快照找到 HI Project 树 HIP1→Case 1→Design1，右键 Case 1 菜单含 Recommend Designs（native command id 7432）。
- 已点 Convert Case→Project（确认框 OK），Ctrl+S 保存：v16_aea.hch 更新为 119383 B（23:28），现为 HI Project 版（HIP1/Design1）。
- 未完成：Recommend Designs 对话框未能弹出（菜单项点击只关闭菜单、无窗口出现；ctypes/agent-desktop/键盘回车/WM_COMMAND 7432 都未触发）。下一步可用真实键鼠人工点一次或换 UIA Invoke 方式。

## 23:48 Recommend Designs 已打通到 Solve；MILP 无解（软件返回）
- 关键发现：HI Project 树里存在 `Design1` 子节点时，右键 Case 1 → Recommend Designs 会静默无响应；**先右键 Design1 → Delete Design（确认 是）** 删除空设计后，再从 Case 1 右键（或直接 BM_CLICK 底部隐藏的 `Recommend Designs` 按钮 hwnd）即可弹出 `Recommend Near-optimal Designs` 对话框（默认 Maximum Designs=10，各物流 Max Split Branches=10）。
- DTmin 输入框是底部 HCustomControl（被横向滚动条遮挡），用 AttachThreadInput+SetFocus+键盘改成 10；点 Solve 后软件仍报 `The mixed integer superstructure formulation failed to generate a solution, no designs were generated.`（ΔTmin=5 与 10 均如此）。
- 已 Ctrl+S 保存：v16_aea.hch 80827 B（23:48，HIP1/Case 1，无 Design1）。
- 下一步（按教程第 16 步）：重新用 Data Transfer from Excel 导入并选 `Do not segment`（不按相变分段），或把 Max Split Branches 降到 5、Maximum Designs 降到 3 再 Solve。

## 12-18 设计生成成功（根因：r05 数据 D1_COND 方向反了）

**结论：Recommend Designs → Solve 已跑通并生成 Design1 / Design2，Ctrl+S 已存 `v16_aea.hch`（430301 B，10:09/10:11）。**

- **根因（推翻了"公式 bug"假说）**：12-17 的 `aea_v16_streams_r05.xlsx` 把热流股 D1_COND 写成 `75→76`（方向反了，变成冷流股 +19001 MWh 级冷负荷）→ 冷热平衡被破坏，QC 目标从 8.866e7 掉到 5.05e7 kJ/h → 公用工程不足 → MILP 整数不可行。XPRESS 19M 节点空转、HiGHS 2115/4601 节点判 Infeasible 都是这个原因。昨晚"129 处矛盾约束"的判断是误读（`-x <= 0` 只是 x≥0，不是强制 x=0）。
- **修正数据 `aea_v16_streams_r30.xlsx`**（3.0K 滑移防退化温度区间 + 方向修正）：
  - C1_REB 101.5→104.5（H 7.9396e7，MCp 2.6465e7）
  - D1_REB 98.0→101.0（H 1.8244e7，MCp 6.0812e6）
  - D1_COND **76.0→73.0**（热流股，冷却；H 1.9001e7，MCp 6.3338e6）
  - 其余 7 股同 r05（0.5K 网格取整）。
- **自算级联三角验证**（ΔTmin=5）：原始 6.639e7/8.866e7；r05（坏）6.623e7/5.050e7；r30 6.595e7/8.823e7 kJ/h —— r30 与原始偏差 0.6%，在 3K 平移精度内。
- **求解过程**：Data Transfer From Excel 导入 aea_r30.xlsx → Recommend Near-optimal Designs 对话框（10 行流股 split=3，Maximum Designs=2）→ Solve。MILP 1292 行/481 列/240 KB（.lp 80 KB，落盘于 tools 目录=进程 cwd）。XPRESS：169 节点、0 秒、gap 0、**1 个整数解**。随后 AEA 生成 A_Design1、A_Design2。
- **HiGHS 快速判定（新工具 `tools/check_milp.py`)**：Solve 点下后 mps 落盘几秒内即可判 Infeasible/Optimal。r30 模型 HiGHS：Optimal，1044 节点，obj≈5e-10（目标函数本身≈0，属可行性型 MILP）。
- **设计性能（AEA Network Performance 面板）**：Heating 6.404e+007 kJ/h（97.10%）、Units 19（126.7%）、Shells 189（439.5%）、Area 8.607e+004 m²（116.1%）、Capital 2.036e+007（148.1%）、Operating 3.751e+005 Cost/s（109.5%）、Total 3.751e+005 Cost/s（109.5%）。Cooling 面板显示 4.362e+008（494.4%）与换热器表负荷之和（CW 6.11e7 + REF 4×~1e7 ≈ 9e7，与目标 8.82e7 吻合）自相矛盾，是面板计显异常，需留意。
- **换热器表**：19 台 E-110…E-128。配对示例：E-112 LPSTEAM(125→124)→C1_REB 6.404e7 kJ/h；E-110 H4_ACID 233.5→121.5→C1_REB 101.5→104.5；E-119 H6_HOT 66.1→28.7→CW 25→26.5；E-124/125/128 →REF −66.5/−70→−65。最大单台 E-122 4.127e4 m²、83 壳、LMTD 4.57 K（面积大，设计不理想）。
- **对话框几何**：Recommend Near-optimal Designs 对话框固定出现在屏幕 (1202,679) 476×346；首行 C1_REB 的 Max Split 单元格打开即编辑态，直接输数字即可；Enter 后编辑框不回下一行，用 Down 键移行再 F2 编辑；Tab 出网格后直接输入即可改 Maximum Designs；最后点 Solve（accessibility 按钮中心 (1579,868)）。

## 12-18 追查 Cooling 494%：是求解后未重算的中间态显示，非设计缺陷

- 重开已存案例（Design1/Design2 都还在），分别看 Performance 面板与 Heat Exchangers 表（表内点单元格 Ctrl+C 可复制「编号/类型标记/负荷」三列，类型 0=冷公用工程、1=热公用工程、255=工艺间）。
- **Design1**：Heating 6.398e7（97.02%）、Cooling 8.626e7（97.77%）、24 单元、248 壳、面积 1.163e5 m²（156.9%）、Capital 2.735e7（199.0%）、Operating/Total 3.263e5（95.31%）。HX 表 E-138/E-119/E-124/E-128/E-135/E-137 …（最大 E-137 7.158e4 m²、144 壳、LMTD 3.217）。
- **Design2**：Heating 6.404e7（97.10%）、**Cooling 8.631e7（97.83%）**、19 单元、189 壳、面积 8.607e4 m²（116.1%）、Capital 2.036e7（148.1%）、Operating/Total 3.265e5（95.35%）。HX 表 E-110…E-128，冷公用工程合计 86.312e6（E-119 61.094e6 CW + E-124 0.433e6 + E-125 6.957e6 + E-128 17.828e6 REF），与面板 8.631e7、目标 8.822e7×97.83% 三方一致。
- **4.362e8 的来源**：它恰等于 19 台负荷总和 4.4135e8 − E-120 负荷 5.139e6（子集搜索唯一解）；求解刚结束时面板的 Cooling 及派生的 Cooling Cost（1.972e5）、Operating/Total（3.751e5）同步偏高；保存重开后全部重算为正确值。→ 结论：**求解器出解后界面摘要未刷新/中间态**，保存的 hch 数据正确（重开即正常）。以后以"保存→重开"后的面板为准。
- 目标页（Targets）复核：Heating 6.595e7、Cooling 8.822e7、Units 12、Area 7.415e4，与自算级联 6.595e7/8.822e7 完全一致（r30 数据）。
- 新踩坑：`focus_window()` 里 `ShowWindow(h, 9)`（SW_RESTORE）会把最大化窗口还原成 1080×602，坐标全错；要么先 maximize 再点，要么别调它。主菜单（File/Edit/…）是独立弹出窗口（#32768），窗口截图看不到，需全屏 ImageGrab；菜单项可用方向键切换抓屏。

## 12-18 继续优化 skill：合成链路封装成 CLI（tools/aea_synth.py）

**换热网络合成能自动化**：能。AEA 的 Recommend Near-optimal Designs 内部就是超结构 MILP（MILP 由 XPRESS 解，模型 `MilpEso0.{lp,mps}` 落进程 cwd），整条链「xlsx → 导入 → 设 split/designs → Solve → 设计节点 → 保存 → 读表核算」已全部脚本化（本轮补了高层封装）。

| 文件 | 作用 |
|---|---|
| `tools/pinch_gate.py` | 求解前数据门禁：方向/焓一致性/半移位级联（QH=max prefix，pinch T*）/最小温度间隔告警。实测：原始 6.6387e7/8.8642e7、r05(坏) 6.6227e7/5.0501e7、r30 6.5948e7/8.8225e7 kJ/h |
| `tools/aea_ops.py` | 高层操作：import_excel / open_recommend / set_design_options / click_solve / save / design_names / select_design / read_hx_table / summarize / ensure_front |
| `tools/aea_synth.py` | CLI：`gate <xlsx>`、`table <hch> [--design A_Design2] [--json out]`、`import <hch> <xlsx>`、`recommend <hch> [--splits 3 --designs 2 --nstreams 10 --wait 900]`、`save <hch>`、`designs <hch>` |
| `tools/check_milp.py` | Solve 后对 MilpEso0.mps 用 HiGHS 1-2 秒判 Optimal/Infeasible |
| `design1_table.json` / `design2_table.json` | 两张设计的换热器表（从界面 Ctrl+C 抓的精确负荷）|

实测：`table --design A_Design2` → 19 台，heating 6.4035e7、cooling 8.6312e7 kJ/h（与面板 97.10%/97.83% 一致）；`table --design A_Design1` → 24 台，heating 6.3983e7、cooling 8.626e7。

新踩坑（已写进函数注释）：
- `focus_window()` 的 `ShowWindow(h,9)` 会把最大化窗口还原成 1080×602 → 只对最小化窗口才还原；
- 前台被别窗口占住（如 Edge）时鼠标/键盘全打到别人身上，单纯 `SetForegroundWindow` 会被前台锁拒绝 → 用 `AttachThreadInput` 的 `bring_to_front()`（aea_drive）；
- 主菜单（File/Edit/…）是 #32768 独立弹窗，窗口截图看不到，要全屏 `PIL.ImageGrab`；菜单项可方向键切换；
- Heat Exchangers 表 Ctrl+C 行为：点【表头行】= 复制整表（初始态=前 3 列块：名称/类型/负荷；类型 0 冷公用、1 热公用、255 工艺间）；点数据格=单格；点过列头后选择收窄为单列；**重新点设计节点可重置选择状态**（`--design` 参数就是干这个的）。
- 设计节点右键菜单：Clone/Rename/Delete Design、Enter Retrofit Mode（无导出）。

## 12-18 10:35-10:55 全部自动化补齐（delete-designs / perf / recommend --clean 端到端）

- **删除设计**：`delete_design` / `delete_all_designs`（aea_ops）+ CLI `delete-designs <hch>`；recommend 加 `--clean` 先清空。关键手势：**必须先左键选中设计节点再右键**（不选中时右键设计节点行弹的是 Scenario 15 项菜单，不是 Design 5 项菜单）；Design 菜单 7426=Delete Design → 确认框 'Aspen Concepts' 标题精确匹配 → 点「是(Y)」。
- **端到端实测**：清空设计后 `aea_synth.py recommend v16_aea.hch --splits 3 --designs 2 --nstreams 10 --wait 600` 一次跑通 → 生成 `A_Design3`（24 台，=旧 Design1）与 `A_Design4`（19 台，=旧 Design2）→ `save`（hch 430329 B，10:48）。
- **Performance 面板读回（新）**：`read_perf` / CLI `perf <hch> [--design X] [--json]` —— 点格+Ctrl+C 可复制单格。坐标：Cost Indexes 值列 x=350/%列 x=430；Network Performance 值列 x=650/%列 x=730；行 y=942/961/978/996/1013。一次读回 20 个数（Heating/Cooling/Operating/Capital/Total 成本 + 百分比、Heating/Cooling kJ/h、Units、Shells、Area 及百分比）。
  - Design3：Heating 6.3983e7 (97.02%)、Cooling 8.626e7 (97.77%)、24 单元/248 壳、Area 1.1633e5 (156.9%)、Capital 2.735e7 (199.0%)、Total 3.263e5 (95.31%)
  - Design4（重开后）：Heating 6.4035e7 (97.10%)、Cooling 8.631e7 (97.83%)、19 单元/189 壳、Area 8.607e4 (116.1%)、Capital 2.036e7 (148.1%)、Total 3.2646e5 (95.35%)
- **494% 复现 + 实锤**：新合成的 Design4 在求解刚结束的 Performance 面板上 Cooling = 4.36228e8（494.45%）、Cooling Cost 1.972e5、Operating 3.751e5；**Ctrl+S 保存 → 重启 AEA 重开后同一设计 Cooling = 8.631e7（97.83%）、Cooling Cost 1.486e5、Total 3.265e5**。→ 求解刚结束时面板的 Cooling 汇总未重算（AEA 自身行为），保存重开即正确；HX 表合计 8.631e7 与目标 8.822e7×97.83% 一致。**读 perf 要在保存重开之后读**。
- **已知不稳定**：HX 表 `table` 的坐标标定随窗口布局漂移——10:48 重启后 HX 表列集变了（少了 Cost 列、列左移），表头 y 从 ~940-956 变成 ~915，且表头点击只复制单列负荷（无名称/类型），`table` 在该布局返回 0。Design3 的表（design3_table.json，24 台）已在旧布局读到并保存；Design4 的表与 design2_table.json 相同（19 台，E-110…E-128）。

## 12-18 11:00 「能正确干活」：run 一键 + verify 自动验收

- **`aea_synth.py run <hch> <xlsx> [--splits 3 --designs 2 --nstreams 10 --dtmin 5]`** 一条命令跑完并验收：
  `gate 门禁 → delete_all_designs → open_recommend → set_design_options → Solve → 等设计节点 → save → taskkill+重启 AEA（重算） → 逐设计 verify → 写 <hch>_verify.json → ALL PASS/FAIL`
  实测：清空 → 合成出 `A_Design7`(24台)/`A_Design8`(19台) → 保存 → 重启 → 6 项检查全过 → **ALL PASS**。
- **`verify_design`（aea_ops）+ `verify` 子命令**：三方对账（目标 ↔ Performance 面板 ↔ HX 表负荷）6 项检查：
  1. heating_pct_selfconsistent：面板 heating/QH_target*100 应=面板 %列（<0.1）
  2. cooling_pct_selfconsistent：同理
  3. heating_near_target：heating/QH_min ∈ [0.85, 1.35]
  4. cooling_near_target：cooling/QC_min ∈ [0.85, 1.35]（**求解后未重算的 494% 状态 ratio=4.94 → 直接 FAIL**）
  5. energy_balance：Σload−heating−cooling=process>0，且 process+heating≈cold_total、process+cooling≈hot_total（<2%）
  6. units_count：HX 表行数 == 面板 units
- **`read_hx_loads`（自适应）**：切 HX 页 → 在 y 908-934 / 938-962 候选带上点表头行 → Ctrl+C 得到「多行纯数字」即 Load 列全部负荷；不再依赖固定 y（重启后 915 / 旧布局 945 都能命中）。若点到不可复制格弹 "Clipboard copy is not implemented." 消息框 → 自动 `确定` 关掉继续。
- 实测结果（Design7/Design8）：24台 6.3983e7/8.626e7 (97.02%/97.77%)、19台 6.4035e7/8.631e7 (97.10%/97.83%)，energy_balance 精确到 4 位有效数字一致。
- 注意：`run` 要求传的 hch/xlsx 路径可解析（内部 abspath，相对路径相对当前 cwd）。

## 12-18 11:20-11:40 补齐：Utility Streams 录入自动化 + import CLI 实测

- **Utility Streams 录入（新）**：`aea_ops.set_utilities(win_id, [(name,tin,tout,cost,htc),...])` / `list_utilities` / `open_case_data_page` + CLI `aea_synth.py utilities <hch> [--add "NAME,TIN,TOUT,COST,HTC" ...]`。
  - 入口：双击树里 Case 1（打开 HI Case workbook，底部页签变 Data|Targets|Range Targets|Designs|Options|Notes）→ 点底部 **Data** 页签（屏幕 (58,1600)）→ 点左侧列表 **Utility Streams**（屏幕 (56,950)）→ 网格。
  - 网格列：Name | Inlet T | Outlet T | Cost Index | Segm | HTC | Target Load | Effective Cp | Target Flowrate | DT Cont. | Utility Status。
  - 粘贴格式（10 字段，Tab 分隔，**Name 后留一个空字段**）：`name \t "" \t tin \t tout \t cost \t "" \t htc \t "" \t "" \t ""`（如 `TESTHOT\t\t200\t190\t5\t\t500\t\t\t`）→ 点 `<empty>` 行 Name 格 → Ctrl+V。实测成功。
  - 找 `<empty>` 行：x=170 从上（y≈936）往下每 7px 点名称格 → Ctrl+C → 读到 `<empty>` 即命中；每贴一条重新扫描（不假设行高）。
  - 实测（试验副本 _util_test.hch，已删）：依次贴入 TESTHOT / TESTCW / TEST3，`list_utilities` 正确列出 `['LPSTEAM','CW','REF','TESTHOT','TESTCW','TEST3']`。
- **`import` CLI 实测**：`aea_synth.py import ../_util_test.hch ../aea_v16_streams_r30.xlsx` → "imported" exit 0（右键 7431 → 对话框填文件名 → 确定 全流程）。
- **`run --import` 第一次**：gate OK → import OK → 但 delete_all_designs 失败（导入后 AEA 忙，右键菜单 0.8s 内没弹出，menu ids=[]）→ 已给 delete_design 加 4 次菜单重试；随后不带 --import 重跑 `run` → **A_Design9(24台) / A_Design10(19台) → ALL PASS**，verify 报告更新。
- 试验副本 _util_test.hch 与 Cases 里临时 xlsx 已删；正式案例保持 A_Design9/10 + verify.json。

## 12-18 11:40-11:55 优化：selftest / reload / Worksheet 坑

- **selftest**：`aea_synth.py selftest <hch> <xlsx>` → gate → 找/启动窗口 → 逐设计 verify → `SELFTEST PASS/FAIL`。实测：重开干净案例后 Design9/10 都 6/6 → SELFTEST PASS（全程约 1.5-2 min）。
- **reload**：`aea_synth.py reload <hch>` = taskkill + 重新 launch + maximize（13.7s），用于丢弃内存改动回到磁盘版本。
- **坑（重要）**：Worksheet 页的 `Tied` 列是复选框——随手点单元格会切换它，直接改坏设计（实测 Design10 被点后 cooling 8.631e7→6.848e7、shells 189→68、area 8.6e4→2.9e4，selftest 抓出 cooling_near_target FAIL ratio 0.776）。**不要在 Worksheet 页乱点**；误点后 `reload` 重开即恢复（磁盘 hch 是干净的）。
- Worksheet 页可读：Load 列在 x≈880（列复制 19 个负荷）、Area 列 x≈930、名称单格 x≈120；但该页有复选框风险，`table`/`verify` 仍走 Heat Exchangers 页。
- README 顶部加了「快速上手」命令表。
