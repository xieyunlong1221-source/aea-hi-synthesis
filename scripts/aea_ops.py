# -*- coding: utf-8 -*-
"""AEA HI Project 高层操作库（全部手势 2026-12-17/18 实测验证）。

所有函数默认窗口已最大化（2880x1804 物理像素环境）；如窗口被还原请先
`maximize(win_id)`。坐标用屏幕物理像素（SetProcessDPIAware 由 aea_drive 负责）。
"""
import os
import shutil
import time

import aea_drive as A

CASES_DIR = r"D:\aspen v14\AspenONE V14.0\6\Aspen Energy Analyzer V14.0\Cases"
MENU_DATA_TRANSFER = 7431   # Case 右键菜单第 8 项
MENU_RECOMMEND = 7432       # 第 9 项（键盘 9xDown+Enter）


def maximize(win_id):
    A.ad("maximize", "--window-id", win_id)
    time.sleep(0.8)


def find_aea_window(hch_base):
    """按标题里含 hch 文件名找 AEA 主窗口，返回 win_id 或 None。"""
    for w in A.list_windows():
        t = w.get("title") or ""
        if hch_base.lower() in t.lower():
            return w["id"]
    return None


def wait_dialog(substr, timeout=15.0):
    """等一个标题包含 substr 的窗口出现，返回窗 dict（id/title/bounds）或 None。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        for w in A.list_windows():
            if substr.lower() in (w.get("title") or "").lower():
                return w
        time.sleep(0.4)
    return None


def _treeitem_center(win_id, name):
    tree = A.snapshot(win_id, interactive=True, bounds=True, compact=True)
    hit = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == "treeitem" and n.get("name") == name:
                hit.append(n.get("bounds"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    if not hit or not hit[0]:
        return None
    b = hit[0]
    return b["x"] + b["width"] // 2, b["y"] + b["height"] // 2


def _select_treeitem(win_id, name):
    """左键点树节点（关键：不先选中时右键设计节点会给 Scenario 菜单而非 Design 菜单）。"""
    pt = _treeitem_center(win_id, name)
    if not pt:
        return False
    A.move_click(pt[0], pt[1])
    time.sleep(0.6)
    return True


def _menu_click(win_id, item_id):
    """右键 Case 1 后按 native id 点菜单项（菜单 owner-draw 无文本）。"""
    _select_treeitem(win_id, "Case 1")
    A.right_click_ref(win_id, "treeitem", "Case 1")
    time.sleep(0.8)
    items = A.menu_item_rects()
    tgt = [it for it in items if it[3] == item_id]
    if not tgt:
        raise RuntimeError("menu item %s not found; got ids=%s" % (item_id, [it[3] for it in items]))
    x1, y1, x2, y2 = tgt[0][2]
    A.move_click((x1 + x2) // 2, (y1 + y2) // 2)
    time.sleep(1.5)


def import_excel(win_id, xlsx_path):
    """Data Transfer From Excel：把 xlsx 复制到 AEA 默认 Cases 目录后经对话框导入。

    返回 True；过程：右键菜单(7431) → 'Open Excel File' 对话框 →
    文件名框点击+全选+键入+回车 → 'Aspen Concepts' 确认框点 确定。
    """
    base = os.path.basename(xlsx_path)
    dst = os.path.join(CASES_DIR, base)
    if os.path.abspath(xlsx_path) != os.path.abspath(dst):
        shutil.copyfile(xlsx_path, dst)
    _menu_click(win_id, MENU_DATA_TRANSFER)
    dlg = wait_dialog("Open Excel File", 10)
    if not dlg:
        raise RuntimeError("Open Excel File dialog not found")
    tree = A.snapshot(dlg["id"], interactive=True, bounds=True, compact=True)
    box = {}

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == "textfield" and n.get("name") == "文件名(N):":
                box["b"] = n["bounds"]
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    b = box.get("b")
    if not b:
        raise RuntimeError("filename textfield not found in dialog")
    A.move_click(b["x"] + b["width"] // 2, b["y"] + b["height"] // 2)
    time.sleep(0.4)
    A.select_all()
    time.sleep(0.2)
    A.type_unicode(base)
    time.sleep(0.3)
    A.tap(13, dt=0.2)
    time.sleep(2.0)
    conf = wait_dialog("Aspen Concepts", 10)
    if conf:
        A.click_ref(conf["id"], "button", "确定")
        time.sleep(1.5)
    return True


def open_recommend(win_id):
    """右键 Case 1 → 9xDown+Enter 打开 Recommend Near-optimal Designs 对话框，返回 dlg win_id。"""
    _select_treeitem(win_id, "Case 1")
    A.right_click_ref(win_id, "treeitem", "Case 1")
    time.sleep(0.8)
    for _ in range(9):
        A.tap(0x28, dt=0.06)
    time.sleep(0.2)
    A.tap(13, dt=0.15)
    time.sleep(2.0)
    dlg = wait_dialog("Recommend Near-optimal Designs", 12)
    if not dlg:
        raise RuntimeError("Recommend Near-optimal Designs dialog not found")
    return dlg["id"]


def set_design_options(dlg_id, n_streams, splits=3, max_designs=2):
    """在 Recommend 对话框里设各流股 Max Split Branches 与 Maximum Designs。

    手势：对话框打开时第一行 C1_REB 的 Max Split 单元格已是编辑态 →
    直接输 splits + Enter；其余 (n_streams-1) 行：Down → F2 → 输数 → Enter；
    Tab 跳出网格 → 输 max_designs + Enter。
    """
    A.type_unicode(str(splits))
    time.sleep(0.15)
    A.tap(13, dt=0.15)
    time.sleep(0.3)
    for _ in range(n_streams - 1):
        A.tap(0x28, dt=0.10)
        time.sleep(0.12)
        A.tap(0x71, dt=0.10)   # F2
        time.sleep(0.12)
        A.type_unicode(str(splits))
        time.sleep(0.12)
        A.tap(13, dt=0.12)
        time.sleep(0.2)
    A.tap(9, dt=0.2)           # Tab -> Maximum Designs
    time.sleep(0.4)
    A.type_unicode(str(max_designs))
    time.sleep(0.15)
    A.tap(13, dt=0.15)
    time.sleep(0.4)


def click_solve(dlg_id):
    A.click_ref(dlg_id, "button", "Solve")


def save(win_id):
    """Ctrl+S 保存案例（焦点需在 AEA 主窗口）。"""
    A.key(0x11)
    time.sleep(0.1)
    A.tap(0x53, dt=0.15)
    A.key(0x11, True)
    time.sleep(2.0)


def design_names(win_id):
    """从控件树抓 A_DesignX 节点名列表。"""
    tree = A.snapshot(win_id, interactive=True, bounds=False, compact=True)
    out = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == "treeitem" and "esign" in str(n.get("name", "")):
                out.append(n.get("name"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    return out


def select_design(win_id, name):
    """点击树里的设计节点（同时重置 Heat Exchangers 表的列选择状态）。"""
    tree = A.snapshot(win_id, interactive=True, bounds=True, compact=True)
    hit = []

    def walk(n):
        if isinstance(n, dict):
            if n.get("role") == "treeitem" and n.get("name") == name:
                hit.append(n.get("bounds"))
            for c in n.get("children") or []:
                walk(c)

    walk(tree)
    if not hit or not hit[0]:
        return False
    b = hit[0]
    A.move_click(b["x"] + b["width"] // 2, b["y"] + b["height"] // 2)
    time.sleep(1.5)
    return True


def ensure_front(win_id):
    """确保 AEA 窗口在前台（后台时鼠标/键盘会打到别的窗口上）。"""
    try:
        h = int(str(win_id).split("-")[1])
    except Exception:
        return False
    return A.bring_to_front(h)


def read_hx_table(win_id, tab_xy=(240, 1590), cell_xy=None, design_name=None):
    """读取 Heat Exchangers 表：点页签 → 点表头 → Ctrl+C → 解析剪贴板。

    返回 [{'name': 'E-112', 'flag': 1, 'load': 6.4035e7}, ...]
    flag: 0=冷公用工程, 1=热公用工程, 255=工艺间换热。
    实测行为（2026-12-18）：
      - 点【表头行】再 Ctrl+C 复制整表：初始选择状态=前3列块（名称/flag/负荷）；
        点过列头后选择收窄为单列（只剩负荷数值）。
      - 重置选择状态：重新点一下设计节点（select_design）。传入 design_name 即先做这步。
      - 需 AEA 窗口在前台且最大化布局。
    """
    import win32clipboard as wc
    import win32con

    ensure_front(win_id)
    time.sleep(0.3)
    if design_name:
        # 实测：点「已选中」的设计节点不触发重绘，选择状态保持收窄（只剩负荷列）。
        # 先切到别的设计再切回来，强制重绘 → 表头 Ctrl+C 才能拿到 3 列块。
        try:
            others = [n for n in design_names(win_id) if n != design_name]
        except Exception:
            others = []
        if others:
            select_design(win_id, others[0])
            time.sleep(0.4)
        select_design(win_id, design_name)
        time.sleep(0.6)
    A.move_click(*tab_xy)
    time.sleep(1.0)
    # 实测（2026-12-18）：点【表头行】再 Ctrl+C 才会复制整表三列块
    # （名称 / 类型标记 / 负荷）；点数据格只复制单格。表头行 y 随窗口布局漂移：
    # 10:15 布局 ~940-956，10:48 重启后布局 ~915（列少了 Cost 列）。
    cands = cell_xy or [(340, 912), (340, 916), (340, 920), (340, 924),
                        (340, 940), (340, 944), (340, 948), (340, 952),
                        (340, 956), (250, 944), (250, 948)]
    if isinstance(cands, tuple):
        cands = [cands]
    for xy in cands:
        A.move_click(*xy)
        time.sleep(0.4)
        txt = _clip_ctrl_c()
        rows = []
        for line in (txt or "").splitlines():
            parts = line.split("\t")
            if len(parts) >= 3:
                try:
                    rows.append({"name": parts[0].strip(), "flag": int(float(parts[1])), "load": float(parts[2])})
                except ValueError:
                    pass
        if rows:
            return rows
    return []


def summarize(rows):
    """由 HX 表行计算供热量/冷却量/单元数。"""
    heat = sum(r["load"] for r in rows if r["flag"] == 1)
    cool = sum(r["load"] for r in rows if r["flag"] == 0)
    proc = sum(r["load"] for r in rows if r["flag"] == 255)
    return {"units": len(rows), "heating": heat, "cooling": cool, "process": proc}


def delete_design(win_id, name):
    """删除一个设计节点：先左键选中 → 右键 → Design 菜单 7426 (Delete Design) → 确认「是(Y)」。

    实测（2026-12-18）：不先左键选中时，右键设计节点行弹出的是 Scenario 菜单（15 项）；
    选中后再右键才是 Design 菜单（5 项：Clone/Rename/Delete Design/Enter Retrofit Mode）。
    """
    ensure_front(win_id)
    time.sleep(0.3)
    _select_treeitem(win_id, name)
    items = []
    for _attempt in range(4):
        A.right_click_ref(win_id, "treeitem", name)
        time.sleep(0.8)
        items = A.menu_item_rects()
        if any(it[3] == 7426 for it in items):
            break
        time.sleep(0.6)
    tgt = [it for it in items if it[3] == 7426]
    if not tgt:
        raise RuntimeError("Delete Design menu item not found; menu ids=%s" % [it[3] for it in items])
    x1, y1, x2, y2 = tgt[0][2]
    A.move_click((x1 + x2) // 2, (y1 + y2) // 2)
    time.sleep(1.6)
    conf = [w["id"] for w in A.list_windows() if (w.get("title") or "") == "Aspen Concepts"]
    if conf:
        A.click_ref(conf[0], "button", "是(Y)")
        time.sleep(1.8)
    return name not in design_names(win_id)


def delete_all_designs(win_id):
    """删光树里全部设计节点（重跑 Recommend Designs 前必须先清空）。返回剩余列表。"""
    for _ in range(10):
        names = design_names(win_id)
        if not names:
            break
        delete_design(win_id, names[0])
    return design_names(win_id)


# ---------------------------------------------------------------------------
# Performance 页（Summary）读回：点格 + Ctrl+C。坐标 1:1 标定（2880x1704 最大化）
# 左表 Network Cost Indexes：值列 x=350，% 列 x=430
# 右表 Network Performance ：值列 x=650，% 列 x=730
# 行 y：Heating 942 / Cooling 961 / Operating 978 / Capital 996 / Total 1013
# ---------------------------------------------------------------------------
_PERF_CELLS = {
    "heating_cost": (350, 942), "heating_cost_pct": (430, 942),
    "cooling_cost": (350, 961), "cooling_cost_pct": (430, 961),
    "operating_cost": (350, 978), "operating_cost_pct": (430, 978),
    "capital_cost": (350, 996), "capital_cost_pct": (430, 996),
    "total_cost": (350, 1013), "total_cost_pct": (430, 1013),
    "heating": (650, 942), "heating_pct": (730, 942),
    "cooling": (650, 961), "cooling_pct": (730, 961),
    "units": (650, 978), "units_pct": (730, 978),
    "shells": (650, 996), "shells_pct": (730, 996),
    "area": (650, 1013), "area_pct": (730, 1013),
}


def _clip_ctrl_c():
    import win32clipboard as wc
    import win32con

    A.key(0x11)
    time.sleep(0.04)
    A.tap(0x43, dt=0.08)
    A.key(0x11, True)
    time.sleep(0.5)
    wc.OpenClipboard()
    try:
        return wc.GetClipboardData(win32con.CF_UNICODETEXT)
    except Exception:
        return ""
    finally:
        wc.CloseClipboard()


def read_perf(win_id, tab_xy=(75, 1590)):
    """读 Performance 页两个表的 20 个数（当前选中设计）。返回 dict（float 或原串）。"""
    ensure_front(win_id)
    time.sleep(0.3)
    A.move_click(*tab_xy)
    time.sleep(1.0)
    out = {}
    for k, xy in _PERF_CELLS.items():
        A.move_click(*xy)
        time.sleep(0.25)
        txt = _clip_ctrl_c().strip()
        try:
            out[k] = float(txt)
        except ValueError:
            out[k] = txt
    return out


def _close_msgbox():
    """关掉 'Aspen Concepts' 消息框（'Clipboard copy is not implemented.' 等）。"""
    for w in A.list_windows():
        if (w.get("title") or "") == "Aspen Concepts":
            A.click_ref(w["id"], "button", "确定")
            time.sleep(0.8)
            return True
    return False


def read_hx_loads(win_id, tab_xy=(240, 1590), x=340, ys=None):
    """自适应读 Heat Exchangers 表的 Load 列（全部单元负荷，按表顺序）。

    表头行 y 随窗口布局漂移（10:15 布局 ~940-956；10:48 重启后 ~915）。
    做法：切页 → 逐候选 y 点表头行 → Ctrl+C → 剪贴板为「多行纯数字」即命中。
    返回 float 列表或 None。
    """
    ensure_front(win_id)
    time.sleep(0.3)
    A.move_click(*tab_xy)
    time.sleep(1.0)
    if ys is None:
        ys = list(range(908, 934, 3)) + list(range(938, 962, 4))
    for y in ys:
        A.move_click(x, y)
        time.sleep(0.25)
        txt = _clip_ctrl_c()
        if "not implemented" in txt:
            _close_msgbox()
            continue
        lines = [ln.strip() for ln in txt.replace("\r", "").split("\n") if ln.strip()]
        if len(lines) >= 3 and all(ln.replace(".", "", 1).replace("-", "", 1).replace("e", "", 1).replace("+", "", 1).isdigit() or _isnum(ln) for ln in lines):
            try:
                return [float(v) for v in lines]
            except ValueError:
                continue
    return None


def _isnum(s):
    try:
        float(s)
        return True
    except Exception:
        return False


def verify_design(win_id, xlsx_path, dtmin=5.0):
    """对当前选中的设计做一致性校验：
      目标(gate 级联) ↔ Performance 面板 ↔ HX 表负荷 三方对账。
    返回 dict：ok(bool) + checks 列表 + 原始数。
    """
    import pinch_gate as G

    ss = G.load_streams(xlsx_path)
    qh, qc, pinch, gap, warn = G.cascade(ss, dtmin)
    hot_tot = sum(s["h"] for s in ss if s["tin"] > s["tout"])
    cold_tot = sum(s["h"] for s in ss if s["tin"] < s["tout"])

    perf = read_perf(win_id)
    loads = read_hx_loads(win_id)
    checks = []

    def chk(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    # 1) perf 百分比自洽：value/target*100 应等于面板 % 列
    if isinstance(perf.get("heating"), float) and isinstance(perf.get("heating_pct"), float):
        exp = perf["heating"] / qh * 100.0
        chk("heating_pct_selfconsistent", abs(exp - perf["heating_pct"]) < 0.1,
            "calc %.2f%% vs panel %.2f%%" % (exp, perf["heating_pct"]))
    if isinstance(perf.get("cooling"), float) and isinstance(perf.get("cooling_pct"), float):
        exp = perf["cooling"] / qc * 100.0
        chk("cooling_pct_selfconsistent", abs(exp - perf["cooling_pct"]) < 0.1,
            "calc %.2f%% vs panel %.2f%%" % (exp, perf["cooling_pct"]))

    # 2) 与目标比较：设计应接近目标（不显著低于目标，也不离谱地高于目标）
    if isinstance(perf.get("heating"), float):
        r = perf["heating"] / qh
        chk("heating_near_target", 0.85 <= r <= 1.35, "ratio %.3f" % r)
    if isinstance(perf.get("cooling"), float):
        r = perf["cooling"] / qc
        chk("cooling_near_target", 0.85 <= r <= 1.35, "ratio %.3f" % r)

    # 3) 能量平衡：Σload − heating − cooling = process；process+heating≈cold_total，process+cooling≈hot_total
    if loads and isinstance(perf.get("heating"), float) and isinstance(perf.get("cooling"), float):
        tot = sum(loads)
        proc = tot - perf["heating"] - perf["cooling"]
        ok = proc > 0 and abs(proc + perf["heating"] - cold_tot) / cold_tot < 0.02 \
             and abs(proc + perf["cooling"] - hot_tot) / hot_tot < 0.02
        chk("energy_balance", ok, "proc %.4e, proc+H %.4e vs cold %.4e, proc+C %.4e vs hot %.4e"
            % (proc, proc + perf["heating"], cold_tot, proc + perf["cooling"], hot_tot))

    # 4) 单元数：表行数 == 面板 units
    if loads is not None and isinstance(perf.get("units"), float):
        chk("units_count", len(loads) == int(round(perf["units"])),
            "table %d vs panel %d" % (len(loads), int(round(perf["units"]))))

    ok = all(c["ok"] for c in checks) and len(checks) >= 4
    return {"ok": ok, "checks": checks, "targets": {"qh": qh, "qc": qc, "pinch": pinch},
            "hot_total": hot_tot, "cold_total": cold_tot,
            "perf": perf, "n_loads": len(loads) if loads else 0}


# ---------------------------------------------------------------------------
# Utility Streams 录入（Data 页 → Utility Streams 子页；2026-12-18 实测）
# 入口：双击 Case 1 打开 HI Case workbook → 底部 "Data" 页签（屏幕 58,1600）
# → 左侧列表 "Utility Streams"（屏幕 56,950）→ 网格逐行粘贴。
# 粘贴格式（10 字段，Tab 分隔，Name 后留一个空字段）：
#   name \t "" \t tin \t tout \t cost \t "" \t htc \t "" \t "" \t ""
# ---------------------------------------------------------------------------
_UTIL_DATA_TAB = (58, 1600)
_UTIL_LIST_ITEM = (56, 950)
_UTIL_NAME_X = 170


def _setclip(text):
    import win32clipboard as wc
    import win32con

    wc.OpenClipboard()
    try:
        wc.EmptyClipboard()
        wc.SetClipboardData(win32con.CF_UNICODETEXT, text)
    finally:
        wc.CloseClipboard()


def _util_find_empty_row(win_id):
    """在 Utility Streams 网格里从上往下点名称格 Ctrl+C，找 '<empty>' 行（返回屏幕 y）。"""
    for y in range(936, 1150, 7):
        A.move_click(_UTIL_NAME_X, y)
        time.sleep(0.25)
        t = _clip_ctrl_c().strip()
        if t == "<empty>":
            return y
    return None


def open_case_data_page(win_id):
    """双击树里的 Case 1 打开 HI Case workbook，并切到 Data 页签。"""
    ensure_front(win_id)
    time.sleep(0.3)
    pt = _treeitem_center(win_id, "Case 1")
    if pt:
        A.move_click(pt[0], pt[1])
        time.sleep(0.15)
        A.move_click(pt[0], pt[1])
        time.sleep(1.2)
    A.move_click(*_UTIL_DATA_TAB)
    time.sleep(1.0)


def set_utilities(win_id, utilities):
    """从 <empty> 行起逐行粘贴公用工程。utilities: [(name, tin, tout, cost, htc), ...]

    每贴一行后重新扫描 <empty> 行位置（不假设行高）。
    返回成功贴入的条数。
    """
    open_case_data_page(win_id)
    A.move_click(*_UTIL_LIST_ITEM)
    time.sleep(1.0)
    n = 0
    for name, tin, tout, cost, htc in utilities:
        y = _util_find_empty_row(win_id)
        if y is None:
            raise RuntimeError("no <empty> row found for %s" % name)
        txt = "%s\t\t%s\t%s\t%s\t\t%s\t\t\t" % (name, tin, tout, cost, htc)
        _setclip(txt)
        A.move_click(_UTIL_NAME_X, y)
        time.sleep(0.3)
        A.key(0x11)
        time.sleep(0.05)
        A.tap(0x56, dt=0.1)   # V
        A.key(0x11, True)
        time.sleep(1.0)
        n += 1
    return n


def list_utilities(win_id):
    """读 Utility Streams 网格的名称列，返回非空行名称列表。"""
    open_case_data_page(win_id)
    A.move_click(*_UTIL_LIST_ITEM)
    time.sleep(1.0)
    out = []
    for y in range(936, 1150, 7):
        A.move_click(_UTIL_NAME_X, y)
        time.sleep(0.25)
        t = _clip_ctrl_c()
        for tok in t.replace("\r", "").split("\n"):
            tok = tok.strip()
            if tok and tok != "<empty>" and tok not in out:
                out.append(tok)
    return out
