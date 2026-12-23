"""可靠度測試：隨機換起火點、人群、人數、濃煙速度，看分流是否仍比各走最近出口好。

執行：python reliability.py（三個場地各 20 種情境）或 python reliability.py 3（各 3 種）
"""

import os
import sys
from concurrent.futures import ProcessPoolExecutor

import evac as E


def one_case(job):
    venue, i = job
    draw, v = E.rng(7000 + i), E.VENUES[venue]
    cell = E.default_scenario(venue).cell
    fire = int(draw() * E.N)
    while cell[fire] != E.FLOOR:
        fire = int(draw() * E.N)
    spread = (14, 9, 6)[int(draw() * 3)]
    count = int(v["people"] * (0.6 + 0.6 * draw()) + 0.5)
    s = E.scenario(venue, count, fire, spread, seed=100 + i)
    plans = E.nearest_plan(s), E.anneal(s, E.kmeans(s, 10))["plan"]
    row = []
    for plan in plans:      # 用規劃時沒看過的 40 組亂數評分
        ms = [E.simulate(s, plan, 9000 + q) for q in range(40)]
        row.append([sum(x) / 40 for x in zip(*((E.cost(m), m["last"], m["exposed"]) for m in ms))])
    return row


if __name__ == "__main__":
    size = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    jobs = [(v, i) for v in E.VENUES for i in range(size)]
    rows = []
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 4)) as pool:
        for (venue, i), row in zip(jobs, pool.map(one_case, jobs)):
            rows.append(row)
            print(f"{E.VENUES[venue]['name']} {i:2}  評分 {row[0][0]:6.1f} → {row[1][0]:6.1f}", flush=True)
    better = sum(b[0] < a[0] - 1e-9 for a, b in rows)
    print(f"\n{len(rows)} 種情境中，{better} 種分流的綜合評分較好")
    for k, name, unit in (1, "最後一人離開", "秒"), (2, "吸到煙的人數", "人"):
        print(f"{name}平均：{sum(a[k] for a, _ in rows) / len(rows):.1f} → {sum(b[k] for _, b in rows) / len(rows):.1f} {unit}")
