# aea-hi-synthesis — AEA 换热网络合成自动化技能

用桌面操控驱动 **Aspen Energy Analyzer (AEA) V14** 做换热网络（HEN）合成与验收的工作流技能：流股数据门禁（夹点目标自算）、Excel 导入、公用工程录入、Recommend Near-optimal Designs 超结构 MILP 求解、Performance 面板与换热器表读回、三方对账（目标 ↔ 面板 ↔ HX 表）校验。适用于 WorkBuddy / Claude Code / Codex 等支持 Skill 的 AI 助手。

## 这个技能做什么

把「流股数据 → 夹点目标 → AEA 合成 → 保存重算 → 自动验收」做成一条命令：

1. **流股门禁（gate）**——不需 AEA，本地自算方向/焓/半移位级联，得出 QH_min / QC_min / 夹点温位（ΔTmin 可调）；
2. **一条龙合成（run）**——清空旧设计 → Recommend 对话框（splits / designs 参数）→ Solve → 等设计节点 → 保存 → 重启 AEA 重算 → 逐设计 verify；
3. **健康检查（selftest）**——只读检查案例与流股一致性；
4. **三方对账**——目标值（gate 自算）↔ Performance 面板 ↔ 换热器表逐项核对，防止「求解后未重算的假数」（如 494% 节能率）；
5. **Utility Streams 录入/修改**（LPSTEAM / CW / REF 等）。

## 目录结构

```
SKILL.md                     技能入口（何时使用、环境前提、命令速查）
scripts/
  aea_synth.py               主命令：gate / run / selftest
  aea_drive.py               AEA 进程驱动（启动/重启/窗口定位）
  aea_ops.py                 桌面操控操作库（对话框、面板、表格读写，坐标标定）
  check_milp.py              MILP 求解结果检查
  pinch_gate.py              夹点门禁（半移位级联、QH_min/QC_min/夹点 T*）
references/
  aea-gui-manual.md          AEA 界面操控手册（控件坐标、操作时序、踩坑记录）
```

## 快速开始

```bash
cd scripts
# 0) 数据门禁（不需 AEA）：方向/焓/半移位级联 → QH_min / QC_min / 夹点 T*
python aea_synth.py gate <streams.xlsx> --dtmin 5

# 1) 一条龙（需 AEA 案例；窗口不存在会自动启动）
python aea_synth.py run <case.hch> <streams.xlsx> [--splits 3 --designs 2 --nstreams 10 --dtmin 5] [--import]

# 2) 健康检查（只读）
python aea_synth.py selftest <case.hch> <streams.xlsx>
```

`run` 流程：`gate → 清空旧设计 → Recommend 对话框(设 split/designs) → Solve → 等设计节点 → Ctrl+S → taskkill+重启 AEA 重算 → 逐设计 verify → 写 <hch>_verify.json → ALL PASS/FAIL`，末尾打印摘要表（units / H / C / % / area / cap / total）。

## 环境前提

- Windows，Aspen Energy Analyzer V14 已安装（`aea_drive.py` 里 `AEA_EXE` 默认 `D:\aspen v14\AspenONE V14.0\6\Aspen Energy Analyzer V14.0\concepts.exe`，不同机器改这一行）；
- AEA 主窗口**最大化**（2880×1804 物理像素、200% DPI 环境标定；坐标 1:1 写死在 `aea_ops.py`，其他分辨率需重标定）；
- Python 依赖：`pywin32`（win32clipboard）、`openpyxl`；`agent-desktop`（`aea_drive.AD` 路径，用于窗口快照/找控件）；
- 输入 xlsx 按 AEA `Stream_Data_Transfer_Template.xlsx` 格式（第 3 行起每行一股：Name / Segment / Inlet T / Outlet T / MCp / Enthalpy / …）。

## 适用场景

- 用 AEA 做夹点分析 / 换热网络合成、批量跑案例；
- 从流股 xlsx 自动出 AEA 设计并读回性能（Heating / Cooling / Units / Shells / Area / Capital / Total）；
- 校验一个 AEA 设计是否与目标一致；
- 录入或修改 Utility Streams。

## 同类工具

Aspen Plus 流程的㶲（有效能）/能量分析见姊妹项目 [aspen-exergy-drop](https://github.com/xieyunlong1221-source/aspen-exergy-drop)：拖入 .bkp 一键出网页报告、夹点分析、热力学图与 Word/Excel 导出。
