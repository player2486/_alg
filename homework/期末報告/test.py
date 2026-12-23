"""測試。執行：python test.py（全部）或 python test.py A*（名稱含關鍵字的那幾項）"""

import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product

import evac as E


def test_每個人都走得到每個出口(pool):
    for v in E.VENUES:
        s = E.default_scenario(v, fire=None)
        assert all(f.d[p] < E.FAR for p in s.people for f in s.base)


def test_往門走_每一格都有更近的下一格(pool):
    for v in E.VENUES:
        s = E.default_scenario(v)
        for f in s.fields(0):
            for p in range(E.N):
                if 0 < f.d[p] < E.FAR:
                    closer, _ = f.step(p)
                    assert closer and all(f.d[q] == f.d[p] - 1 for q in closer)


def test_A星和BFS路徑一樣長(pool):
    for v in E.VENUES:
        s = E.default_scenario(v)
        for i, cells in enumerate(s.exits):
            d = s.fields(0)[i].d
            for p in s.people:
                path, _ = E.astar(s, p, i)
                if d[p] == E.FAR:
                    assert not path
                    continue
                # 距離場以整個門為目標，A* 以門的第一格為目標，差距不超過門寬
                assert 0 <= len(path) - 1 - d[p] < len(cells)
                assert all(s.cell[q] == E.FLOOR for q in path)
                assert all(b in E.NEAR[a] for a, b in zip(path, path[1:]))


def test_模擬人數守恆且不重疊(pool):
    for v in E.VENUES:
        s = E.default_scenario(v)
        m = E.simulate(s, E.nearest_plan(s), 5, record=True)
        assert sum(m["load"]) + m["stuck"] == len(s.people)
        for frame in m["frames"]:
            inside = [p for p in frame if p >= 0]
            assert len(set(inside)) == len(inside)
        assert E.simulate(s, E.nearest_plan(s), 5)["last"] == m["last"]


def test_KMeans誤差只降不升(pool):
    for v in E.VENUES:
        for seed in range(1, 6):
            x = E.kmeans(E.default_scenario(v), 8, seed)["inertia"]
            assert all(b <= a + 1e-6 for a, b in zip(x, x[1:]))


def test_退火對照窮舉最佳解(pool):
    s, seeds = E.default_scenario("school", count=120), (11, 12)
    km = E.kmeans(s, 4)
    plans = [E.expand(s, km, g) for g in product(range(-1, 4), repeat=4)]     # 625 種
    costs = [E.cost(m) for m in E.run_all([(s, p, q) for p in plans for q in seeds], pool)]
    best = min((a + b) / 2 for a, b in zip(costs[::2], costs[1::2]))
    found = E.anneal(s, km, seeds=seeds)["cost"]
    assert found <= best * 1.03
    return f"退火 {found:.1f}，最佳 {best:.1f}"


def full_run(venue, pool):
    s = E.default_scenario(venue)
    r = E.anneal(s, E.kmeans(s, 10), pool=pool)
    assert r["cost"] <= r["base"]
    assert len(E.exit_failures(s, pool=pool)) == 2 ** len(s.exits) - 1
    a, b = E.monte_carlo(s, [E.nearest_plan(s), r["plan"]], 100, pool=pool)
    return " → ".join(f"{sum(m['last']) / 100:.1f} 秒、{m['exposed']:.1f} 人吸到煙" for m in (a, b))


def test_完整流程_學校(pool):
    return full_run("school", pool)


def test_完整流程_大賣場(pool):
    return full_run("mall", pool)


def test_完整流程_演唱會(pool):
    return full_run("hall", pool)


if __name__ == "__main__":
    keyword = sys.argv[1] if len(sys.argv) > 1 else ""
    with ProcessPoolExecutor(4) as pool:
        for name, test in list(globals().items()):
            if name.startswith("test_") and keyword.replace("*", "星") in name:
                print("通過", name[5:], test(pool) or "", flush=True)
