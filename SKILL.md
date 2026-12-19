---
name: aea-hi-synthesis
description: 用桌面操控驱动 Aspen Energy Analyzer (AEA) V14 做换热网络合成与验收：流股数据门禁（夹点目标自算）、Excel 导入、公用工程录入、Recommend Near-optimal Designs 超结构 MILP 求解、Performance 面板与换热器表读回、三方对账（目标↔面板↔HX 表）校验。当用户要求用 AEA 做夹点/换热网络合成、自动生成或重跑设计、读回设计性能、或校验 AEA 结果是否正确时使用。
agent_created: true
---

# AEA 换热网络合成自动化（aea-hi-synthesis）

用 `scripts/aea_synth.py` 一条命令驱动 Aspen Energy Analyzer V14 完成「流股数据 → 目标 → 公用工程 → Recommend Designs 合成 → 保存 → 重启重算 → 自动验收」全链，并自带门禁与三方对账校验。

## 何时使用

- 用 Aspen Energy Analyzer 做夹点分析 / 换热网络（HEN）合成、批量跑案例
- 从流股 xlsx 自动出 AEA 设计并读回性能（Heating/Cooling/Units/Shells/Area/Capital/Total）
- 校验一个 AEA 设计是否与目标一致（防止「求解后未重算的 494% 假数」之类问题）
- 录入或修改 Utility Streams（LPSTEAM/CW/REF 等）

## 环境前提

- Windows，AEA V14 已安装（`aea_drive.py` 里 `AEA_EXE` 默认 `D:\aspen v14\AspenONE V14.0\6\Aspen Energy Analyzer V14.0\concepts.exe`，不同机器改这一行）
- AEA 主窗口**最大化**（2880×1804 物理像素、200% DPI 环境标定；坐标 1:1 写死在 `aea_ops.py`）
- Python 依赖：`pywin32`（win32clipboard）、`openpyxl`；`agent-desktop`（`aea_drive.AD` 路径，用于窗口快照/找控件）
- 输入 xlsx 按 AEA `Stream_Data_Transfer_Template.xlsx` 格式（第 3 行起每行一股：Name/Segment/Inlet T/Outlet T/MCp/Enthalpy/...）

## 快速开始

```bash
cd <skill>/scripts
# 0) 数据门禁（不需 AEA）：方向/焓/半移位级联 → QH_min / QC_min / 夹点 T*
python aea_synth.py gate <streams.xlsx> --dtmin 5

# 1) 一条龙（需 AEA 打开着案例；窗口不存在会自动启动）
python aea_synth.py run <case.hch> <streams.xlsx> [--splits 3 --designs 2 --nstreams 10 --dtmin 5] [--import]

# 2) 健康检查（只读）
python aea_synth.py selftest <case.hch> <streams.xlsx>
```

`run` 的流程：`gate → 清空旧设计 → Recommend 对话框(设 split/designs) → Solve → 等设计节点 → Ctrl+S → taskkill+重启 AEA 重算 → 逐设计 verify → 写 <hch>_verify.json → ALL PASS/FAIL`，末尾打印摘要表（units / H / C / % / area / cap / total）。

## 子命令一览

| 命令 | 作用 |
|---|---|
| `gate <xlsx> [--dtmin 5]` | 数据门禁：方向/焓一致性/半移位级联目标/最小温度间隔告警；返回码 1=有告警 |
| `import <hch> <xlsx>` | Data Transfer From Excel（复制 xlsx 到 AEA Cases 目录→对话框→确认） |
| `utilities <hch> [--add "NAME,TIN,TOUT,COST,HTC" ...]` | 列出/追加 Utility Streams（Data 页→Utility Streams 子页，10 字段粘贴） |
| `recommend <hch> [--splits 3 --designs 2 --nstreams 10] [--clean]` | 打开 Recommend Near-optimal Designs→设参→Solve→等设计节点 |
| `delete-designs <hch>` | 删光全部设计节点（先左键选中再右键→7426→确认「是(Y)」） |
| `save <hch>` / `designs <hch>` / `reload <hch>` | Ctrl+S 保存 / 列设计节点 / taskkill+重启（丢弃内存改动） |
| `perf <hch> [--design X] [--json f]` | 读 Performance 面板 20 个数（成本指数+百分比、kJ/h、units、shells、area） |
| `table <hch> [--design X] [--json f]` | 读 Heat Exchangers 表（名称/类型/负荷 三列块；类型 0=冷公用、1=热公用、255=工艺间） |
| `verify <hch> <xlsx> [--design X] [--dtmin 5]` | 单设计三方对账 6 项：pct 自洽×2、near_target×2、energy_balance、units_count；退出码 2=FAIL |
| `selftest <hch> <xlsx>` | gate + 窗口/设计 + 逐设计 verify → SELFTEST PASS/FAIL |
| `run <hch> <xlsx> [...]` | 全链（见上） |

`--design X` 会先点设计节点重置 HX 表选择状态（先切到别的设计再切回来，强制重绘）。

## 校验逻辑（verify，核心正确性保障）

- **heating_pct_selfconsistent / cooling_pct_selfconsistent**：面板值/目标×100 应等于面板 % 列（<0.1）
- **heating_near_target / cooling_near_target**：面板值/目标 ∈ [0.85, 1.35]（**求解后未重算的 494% 状态 ratio=4.94 → FAIL**）
- **energy_balance**：Σ(HX 表负荷) − heating − cooling = process > 0，且 process+heating ≈ cold_total、process+cooling ≈ hot_total（<2%）
- **units_count**：HX 表行数 == 面板 units
- 目标由 `pinch_gate` 从 xlsx 现算（QH_min = max prefix，不是 −min prefix），不依赖手填

## 关键坑（都在函数注释里）

1. **求解后面板 Cooling 可能是未重算的假数**（如 494%）：必须 保存→重启 AEA→再读；`run` 已内置重启，`verify` 会抓住这种状态。
2. **不要点 Worksheet 页的单元格**：`Tied` 列是复选框，点一下就改设计；误点用 `reload` 重开磁盘版恢复。
3. **`ShowWindow(h,9)` 会把最大化窗口还原**（坐标全偏）→ `focus_window` 只对最小化窗口还原。
4. **前台被别的窗口占住时**点击/键盘全打到别人身上 → 用 `aea_ops.ensure_front`（AttachThreadInput 的 `bring_to_front`）。
5. **右键设计节点前必须先左键选中**（否则弹的是 Scenario 15 项菜单，不是 Design 5 项菜单）。
6. **HX 表 Ctrl+C**：点【表头行】= 复制整表三列块（初始态）；点数据格=单格；点过列头后收窄为单列；切设计节点可重置。表头行 y 随布局漂移（915 或 945），`read_hx_loads` 用候选带自适应。
7. **主菜单是 #32768 独立弹窗**，窗口截图看不到；菜单无文本（owner-draw），用 `menu_item_rects()` 按 native id 点。
8. **AEA 进程会偶发静默退出**：`run`/`selftest` 已含「找不到窗口就重新 launch」。
9. **弹「Clipboard copy is not implemented.」消息框**：`_close_msgbox()` 自动点确定。
10. **删除确认框**标题正好是 `Aspen Concepts`（与主窗口标题含同名），要精确 `title == "Aspen Concepts"` 匹配。

## 参考

- `references/aea-gui-manual.md`：全部坐标、手势细节、12-16~12-18 的踩坑与验证记录（按需 grep 查阅）
- `scripts/aea_drive.py`：底层（窗口/快照/菜单/键盘鼠标/剪贴板/bring_to_front）
- `scripts/aea_ops.py`：高层操作（import/recommend/delete/read_perf/read_hx_loads/verify/utilities…）
- `scripts/aea_synth.py`：CLI 入口
- `scripts/pinch_gate.py`：门禁/级联
- `scripts/check_milp.py`：Solve 后对 `MilpEso0.mps` 用 HiGHS 1-2 秒判 Optimal/Infeasible
