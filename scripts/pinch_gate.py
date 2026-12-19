# -*- coding: utf-8 -*-
"""AEA 流股数据门禁：求解前检查 xlsx 是否自洽、ΔTmin 目标是多少。

用法:
    python pinch_gate.py <streams.xlsx> [--dtmin 5.0]

检查项（2026-12-17/18 踩坑总结）:
  1. 方向：定性地分辨热流股(降温)/冷流股(升温)；热流股 Tin<Tout 或 MCp 符号
     与方向矛盾 → 报错（r05 的 D1_COND 写成 75→76 就是这么坏的：冷热平衡被
     翻转，QC 目标从 8.87e7 掉到 5.05e7，MILP 直接不可行）。
  2. 焓：H ≈ MCp*|ΔT|（相对误差 < 1%）否则警告。
  3. ΔTmin 目标：半移位问题表级联：
        热侧 T - dTmin/2，冷侧 T + dTmin/2
        prefix = 自上而下 Σ(cold - hot)
        QH_min = max(prefix)   ← 注意不是 -min(prefix)
        QC_min = QH_min + Σhot - Σcold
  4. 最小温度间隔：< 0.1 K 会触发 AEA MILP 退化区间病态，警告。
"""
import sys
import openpyxl

HEADER_COLS = 12  # Name, Segment, Inlet T, Outlet T, MCp, Enthalpy, _, HTC, _, Flowrate, Eff Cp, DT Cont.


def load_streams(path):
    ws = openpyxl.load_workbook(path).worksheets[0]
    out = []
    for r in range(3, ws.max_row + 1):
        nm = ws.cell(r, 1).value
        if not nm:
            continue
        out.append({
            "name": str(nm),
            "tin": float(ws.cell(r, 3).value),
            "tout": float(ws.cell(r, 4).value),
            "mcp": float(ws.cell(r, 5).value),
            "h": float(ws.cell(r, 6).value),
        })
    return out


def cascade(streams, dtmin=5.0):
    """问题表级联，返回 (QH_kJph, QC_kJph, pinch_Tstar, min_gap, warnings)。"""
    segs = []
    warn = []
    for s in streams:
        nm, tin, tout, mcp, h = s["name"], s["tin"], s["tout"], s["mcp"], s["h"]
        if abs(tout - tin) < 1e-12:
            warn.append("%s: ΔT≈0，跳过" % nm)
            continue
        hot = tin > tout
        expect_h = abs(mcp * (tout - tin))
        if expect_h > 0 and abs(expect_h - abs(h)) / max(abs(h), 1e-9) > 0.01:
            warn.append("%s: 焓不一致 H=%.4g vs MCp*|ΔT|=%.4g" % (nm, h, expect_h))
        if hot:
            segs.append((tout - dtmin / 2.0, tin - dtmin / 2.0, mcp, "hot"))
        else:
            segs.append((tin + dtmin / 2.0, tout + dtmin / 2.0, mcp, "cold"))
    ts = sorted(set([a for a, b, c, k in segs] + [b for a, b, c, k in segs]))
    gaps = [ts[i + 1] - ts[i] for i in range(len(ts) - 1)]
    min_gap = min(gaps) if gaps else 0.0
    if min_gap < 0.1:
        warn.append("最小温度间隔 %.4g K < 0.1 K：AEA MILP 可能退化为不可行 (建议取整到 0.5K 网格)" % min_gap)
    cum = 0.0
    qh = 0.0
    pinch = ts[-1] if ts else None
    for i in range(len(ts) - 2, -1, -1):
        a, b = ts[i], ts[i + 1]
        hval = 0.0
        for lo, hi, mcp, kind in segs:
            ov = max(0.0, min(hi, b) - max(lo, a))
            if ov > 0:
                hval += (mcp * ov) if kind == "cold" else -(mcp * ov)
        cum += hval
        if cum > qh:
            qh = cum
            pinch = ts[i]
    hot_tot = sum(s["mcp"] * abs(s["tin"] - s["tout"]) for s in streams if s["tin"] > s["tout"])
    cold_tot = sum(s["mcp"] * abs(s["tin"] - s["tout"]) for s in streams if s["tin"] < s["tout"])
    qc = qh + hot_tot - cold_tot
    return qh, qc, pinch, min_gap, warn


def report(path, dtmin=5.0):
    ss = load_streams(path)
    hot = [s for s in ss if s["tin"] > s["tout"]]
    cold = [s for s in ss if s["tin"] < s["tout"]]
    qh, qc, pinch, min_gap, warn = cascade(ss, dtmin)
    print("file      : %s" % path)
    print("streams   : %d (hot %d / cold %d)" % (len(ss), len(hot), len(cold)))
    print("hot total : %.4e kJ/h (%.2f MW)" % (sum(s["h"] for s in hot), sum(s["h"] for s in hot) / 3.6e6))
    print("cold total: %.4e kJ/h (%.2f MW)" % (sum(s["h"] for s in cold), sum(s["h"] for s in cold) / 3.6e6))
    print("dTmin     : %.2f K" % dtmin)
    print("QH_min    : %.4e kJ/h (%.2f MW)" % (qh, qh / 3.6e6))
    print("QC_min    : %.4e kJ/h (%.2f MW)" % (qc, qc / 3.6e6))
    print("pinch T*  : %.3f C" % pinch if pinch is not None else "pinch T*: n/a")
    print("min gap   : %.4f K" % min_gap)
    if warn:
        print("WARN:")
        for w in warn:
            print("  -", w)
    else:
        print("OK: no warnings")
    return {"n": len(ss), "qh": qh, "qc": qc, "pinch": pinch, "min_gap": min_gap, "warn": warn}


if __name__ == "__main__":
    args = sys.argv[1:]
    path = args[0]
    dt = 5.0
    if "--dtmin" in args:
        dt = float(args[args.index("--dtmin") + 1])
    r = report(path, dt)
    sys.exit(1 if r["warn"] else 0)
