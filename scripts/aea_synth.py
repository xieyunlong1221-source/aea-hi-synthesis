# -*- coding: utf-8 -*-
"""AEA HI Project 换热网络合成 CLI —— 一键入口。

子命令:
  gate      <xlsx> [--dtmin 5]        求解前数据门禁（pinch_gate：方向/焓/级联目标）
  table     <hch> [--json out.json]   读当前 AEA 窗口 Heat Exchangers 表并汇总
  import    <hch> <xlsx>              Data Transfer From Excel 导入
  recommend <hch> [--splits 3] [--designs 2] [--nstreams 10] [--wait 900]
                                      Recommend Near-optimal Designs → Solve → 等设计节点
  save      <hch>                     Ctrl+S 保存
  designs   <hch>                     列当前树里的设计节点

<hch> 可给完整路径或文件名（按窗口标题匹配，需 AEA 已打开该案例）。
前置条件：AEA 窗口已最大化（2880x1804 物理像素环境，200% DPI）。
"""
import argparse
import json
import os
import sys
import time

import aea_drive as A
import aea_ops as O
import pinch_gate as G


def _win(hch):
    wid = O.find_aea_window(os.path.basename(hch))
    if not wid:
        raise SystemExit("AEA window for %s not found (is AEA running with the case open?)" % hch)
    return wid


def main():
    ap = argparse.ArgumentParser(prog="aea_synth")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("gate")
    p.add_argument("xlsx")
    p.add_argument("--dtmin", type=float, default=5.0)

    p = sub.add_parser("table")
    p.add_argument("hch")
    p.add_argument("--json", dest="json_out")
    p.add_argument("--design", default=None, help="先点该设计节点重置选择状态，如 A_Design2")

    p = sub.add_parser("import")
    p.add_argument("hch")
    p.add_argument("xlsx")

    p = sub.add_parser("recommend")
    p.add_argument("hch")
    p.add_argument("--splits", type=int, default=3)
    p.add_argument("--designs", type=int, default=2)
    p.add_argument("--nstreams", type=int, default=10)
    p.add_argument("--wait", type=int, default=900)
    p.add_argument("--clean", action="store_true", help="先删除全部旧设计节点")

    p = sub.add_parser("save")
    p.add_argument("hch")

    p = sub.add_parser("designs")
    p.add_argument("hch")

    p = sub.add_parser("delete-designs")
    p.add_argument("hch")

    p = sub.add_parser("utilities")
    p.add_argument("hch")
    p.add_argument("--add", action="append", default=[],
                   help='NAME,TIN,TOUT,COST,HTC  （可重复；不带 --add 则列出）')

    p = sub.add_parser("perf")
    p.add_argument("hch")
    p.add_argument("--json", dest="json_out")
    p.add_argument("--design", default=None)

    p = sub.add_parser("verify")
    p.add_argument("hch")
    p.add_argument("xlsx")
    p.add_argument("--design", default=None)
    p.add_argument("--dtmin", type=float, default=5.0)

    p = sub.add_parser("reload")
    p.add_argument("hch")

    p = sub.add_parser("selftest")
    p.add_argument("hch")
    p.add_argument("xlsx")
    p.add_argument("--dtmin", type=float, default=5.0)

    p = sub.add_parser("run")
    p.add_argument("hch")
    p.add_argument("xlsx")
    p.add_argument("--splits", type=int, default=3)
    p.add_argument("--designs", type=int, default=2)
    p.add_argument("--nstreams", type=int, default=10)
    p.add_argument("--dtmin", type=float, default=5.0)
    p.add_argument("--wait", type=int, default=600)
    p.add_argument("--import", dest="do_import", action="store_true", help="先 Data Transfer From Excel 导入 xlsx")

    a = ap.parse_args()

    if a.cmd == "gate":
        r = G.report(a.xlsx, a.dtmin)
        sys.exit(1 if r["warn"] else 0)

    if a.cmd == "table":
        wid = _win(a.hch)
        rows = O.read_hx_table(wid, design_name=a.design)
        s = O.summarize(rows)
        out = {"units": s["units"], "heating": s["heating"], "cooling": s["cooling"],
               "process": s["process"], "rows": rows}
        txt = json.dumps(out, indent=1)
        print(txt)
        if a.json_out:
            open(a.json_out, "w", encoding="utf-8").write(txt)
        return

    if a.cmd == "import":
        wid = _win(a.hch)
        O.ensure_front(wid)
        O.import_excel(wid, a.xlsx)
        print("imported", a.xlsx)
        return

    if a.cmd == "recommend":
        wid = _win(a.hch)
        O.ensure_front(wid)
        if a.clean:
            rest = O.delete_all_designs(wid)
            print("cleaned designs ->", rest)
        dlg = O.open_recommend(wid)
        O.set_design_options(dlg, a.nstreams, a.splits, a.designs)
        O.click_solve(dlg)
        print("solve clicked; waiting for design nodes ...")
        t0 = time.time()
        while time.time() - t0 < a.wait:
            time.sleep(5)
            try:
                names = O.design_names(wid)
            except Exception:
                names = []
            if names:
                print("designs:", names)
                break
        else:
            print("timeout: no design node appeared within %ds" % a.wait)
        return

    if a.cmd == "save":
        wid = _win(a.hch)
        O.ensure_front(wid)
        O.save(wid)
        print("saved (Ctrl+S)")
        return

    if a.cmd == "designs":
        wid = _win(a.hch)
        print(O.design_names(wid))
        return

    if a.cmd == "perf":
        wid = _win(a.hch)
        if a.design:
            O.ensure_front(wid)
            O.select_design(wid, a.design)
            time.sleep(0.8)
        d = O.read_perf(wid)
        txt = json.dumps(d, indent=1)
        print(txt)
        if a.json_out:
            open(a.json_out, "w", encoding="utf-8").write(txt)
        return

    if a.cmd == "reload":
        import subprocess
        hch = os.path.abspath(a.hch)
        subprocess.run(["taskkill", "/IM", "concepts.exe", "/F"], capture_output=True)
        time.sleep(2)
        w = A.launch(hch)
        time.sleep(8)
        O.maximize(w["win_id"])
        wid = O.find_aea_window(os.path.basename(hch))
        print("reloaded:", wid, O.design_names(wid) if wid else None)
        return

    if a.cmd == "selftest":
        import subprocess
        a.hch = os.path.abspath(a.hch)
        a.xlsx = os.path.abspath(a.xlsx)
        print("[1] gate ...")
        g = G.report(a.xlsx, a.dtmin)
        wid = O.find_aea_window(os.path.basename(a.hch))
        if not wid:
            print("[2] AEA window not found -> launching ...")
            w = A.launch(a.hch)
            time.sleep(8)
            O.maximize(w["win_id"])
            wid = O.find_aea_window(os.path.basename(a.hch))
        if not wid:
            print("SELFTEST FAIL: cannot find/launch AEA window")
            sys.exit(2)
        O.ensure_front(wid)
        names = O.design_names(wid)
        print("[2] window:", wid, "designs:", names)
        if not names:
            print("SELFTEST FAIL: no designs in tree")
            sys.exit(2)
        ok_all = True
        for nm in names:
            O.select_design(wid, nm)
            time.sleep(0.8)
            r = O.verify_design(wid, a.xlsx, a.dtmin)
            ok_all = ok_all and r["ok"]
            print("[3] verify %s -> %s (%d/%d)" % (nm, "PASS" if r["ok"] else "FAIL",
                  sum(1 for c in r["checks"] if c["ok"]), len(r["checks"])))
            for c in r["checks"]:
                if not c["ok"]:
                    print("    FAIL", c["check"], "|", c["detail"])
        print("SELFTEST PASS" if ok_all else "SELFTEST FAIL")
        sys.exit(0 if ok_all else 2)

    if a.cmd == "run":
        import subprocess
        a.hch = os.path.abspath(a.hch)
        a.xlsx = os.path.abspath(a.xlsx)
        g = G.report(a.xlsx, a.dtmin)
        wid = O.find_aea_window(os.path.basename(a.hch))
        if not wid:
            w = A.launch(a.hch)
            time.sleep(8)
            O.maximize(w["win_id"])
            wid = O.find_aea_window(os.path.basename(a.hch))
        O.ensure_front(wid)
        if a.do_import:
            O.import_excel(wid, a.xlsx)
            print("[run] imported", a.xlsx)
        rest = O.delete_all_designs(wid)
        print("[run] cleaned designs ->", rest)
        dlg = O.open_recommend(wid)
        O.set_design_options(dlg, a.nstreams, a.splits, a.designs)
        O.click_solve(dlg)
        print("[run] solve clicked; waiting ...")
        t0 = time.time()
        names = []
        while time.time() - t0 < a.wait:
            time.sleep(5)
            try:
                names = O.design_names(wid)
            except Exception:
                names = []
            if names:
                break
        print("[run] designs:", names)
        if not names:
            print("[run] FAILED: no designs generated")
            sys.exit(3)
        O.save(wid)
        print("[run] saved; relaunch AEA for recalculation ...")
        subprocess.run(["taskkill", "/IM", "concepts.exe", "/F"], capture_output=True)
        time.sleep(2)
        w = A.launch(a.hch)
        time.sleep(8)
        O.maximize(w["win_id"])
        wid = O.find_aea_window(os.path.basename(a.hch))
        allok = True
        report = {}
        for nm in names:
            O.ensure_front(wid)
            O.select_design(wid, nm)
            time.sleep(0.8)
            r = O.verify_design(wid, a.xlsx, a.dtmin)
            report[nm] = r
            print("[verify] %s ok=%s" % (nm, r["ok"]))
            for c in r["checks"]:
                print("   %s %s | %s" % ("PASS" if c["ok"] else "FAIL", c["check"], c["detail"]))
            allok = allok and r["ok"]
        out = os.path.splitext(a.hch)[0] + "_verify.json"
        open(out, "w", encoding="utf-8").write(json.dumps(report, indent=1, ensure_ascii=False))
        print("[run] verify report ->", out)
        print("[run] ---- summary ----")
        for nm in names:
            p = report[nm]["perf"]
            print("  %-10s units=%2d  H=%.4e (%5.2f%%)  C=%.4e (%5.2f%%)  area=%.4e  cap=%.4e  total=%.4e"
                  % (nm, int(p.get("units", 0)), p.get("heating", 0), p.get("heating_pct", 0),
                     p.get("cooling", 0), p.get("cooling_pct", 0), p.get("area", 0),
                     p.get("capital_cost", 0), p.get("total_cost", 0)))
        print("[run] ALL PASS" if allok else "[run] SOME CHECKS FAILED")
        sys.exit(0 if allok else 2)

    if a.cmd == "verify":
        wid = _win(a.hch)
        if a.design:
            O.ensure_front(wid)
            O.select_design(wid, a.design)
            time.sleep(0.8)
        r = O.verify_design(wid, a.xlsx, a.dtmin)
        print(json.dumps(r, indent=1, ensure_ascii=False))
        sys.exit(0 if r["ok"] else 2)

    if a.cmd == "utilities":
        wid = _win(a.hch)
        if a.add:
            us = []
            for spec in a.add:
                parts = [x.strip() for x in spec.split(",")]
                if len(parts) != 5:
                    raise SystemExit("bad --add spec (need NAME,TIN,TOUT,COST,HTC): %s" % spec)
                us.append((parts[0], float(parts[1]), float(parts[2]), float(parts[3]), float(parts[4])))
            n = O.set_utilities(wid, us)
            print("pasted", n, "utilities")
        print("utilities:", O.list_utilities(wid))
        return

    if a.cmd == "delete-designs":
        wid = _win(a.hch)
        O.ensure_front(wid)
        rest = O.delete_all_designs(wid)
        print("designs after delete:", rest)
        return


if __name__ == "__main__":
    main()
