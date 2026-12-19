# -*- coding: utf-8 -*-
"""AEA 求解快速判定：对 MilpEso0.mps/.lp 跑 HiGHS，秒级判可行/不可行。

用法:
    python check_milp.py <MilpEso0.mps> [time_limit_s]

背景：AEA Recommend Designs 的 MILP 落到进程 cwd 的 MilpEso0.{lp,mps}。
若模型整数不可行，XPRESS 会在 B&B 里空转很久（19M 节点仍 0 解）；HiGHS
在几千节点内即可给出 Infeasible/Optimal 判定，用来在点 Solve 后按分钟级
而不是小时级迭代数据。
"""
import sys
import time


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    path = sys.argv[1]
    tl = float(sys.argv[2]) if len(sys.argv) > 2 else 120.0
    import highspy
    h = highspy.Highs()
    h.setOptionValue("time_limit", tl)
    h.setOptionValue("output_flag", False)
    st = h.readModel(path)
    if not st:
        print("readModel failed:", st)
        return 2
    t0 = time.time()
    h.run()
    info = h.getInfo()
    lp = h.getLp()
    print("model      : %s" % path)
    print("status     : %s" % h.modelStatusToString(h.getModelStatus()))
    print("objective  : %.6g" % info.objective_function_value)
    print("nodes      : %d" % info.mip_node_count)
    print("rows x cols: %d x %d" % (lp.num_row_, lp.num_col_))
    print("wall       : %.1f s" % (time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
