"""緊急疏散模擬的核心：場地、人群模擬與所有演算法。只用標準函式庫。

單位：1 格 = 0.5 公尺，1 拍 = 0.4 秒，所以一般人每拍走 1 格，約 1.25 公尺／秒。
地圖座標 (x, y) 存成一個整數 p = y * W + x。

「人為什麼會往門走」看這兩個函式就夠了：
    bfs_field()  從門往回搜，算出每一格離門幾步
    simulate()   每個人每拍看上下左右，走到步數比較小的那一格
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import deque
from functools import lru_cache
from itertools import accumulate

W, H = 64, 36
N = W * H
TICK = 0.4          # 一拍幾秒
GATE = 4            # 門的每一格每 4 拍通過 1 人，約 1.25 人／公尺／秒
EPOCH = 15          # 每 15 拍依濃煙位置重算一次路線
MAX_TICKS = 1500    # 10 分鐘還沒出來就算未撤離
FAR = 30000         # 走不到
FLOOR, WALL, BLOCK = 0, 1, 2   # BLOCK：桌椅、貨架、障礙物


def at(x, y):
    return y * W + x


# ---------- 亂數（mulberry32）：同一個種子永遠得到同一串數字，結果才能重現 ----------

def rng(seed):
    a = seed & 0xFFFFFFFF

    def draw():
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = ((a ^ (a >> 15)) * (1 | a)) & 0xFFFFFFFF
        t = ((t + (((t ^ (t >> 7)) * (61 | t)) & 0xFFFFFFFF)) & 0xFFFFFFFF) ^ t
        return (t ^ (t >> 14)) / 4294967296

    return draw


_streams = {}


def stream(seed):
    """和 rng(seed) 同一串數字，但會記住算過的部分，退火重複用同一個種子時比較快。"""
    if seed not in _streams:
        if len(_streams) > 16:
            _streams.clear()
        _streams[seed] = ([], rng(seed))
    cache, draw = _streams[seed]
    i = 0
    while True:
        if i == len(cache):
            cache.extend(draw() for _ in range(4096))
        yield cache[i]
        i += 1


# ---------- 場地 ----------

class Builder:
    def __init__(self):
        self.cell = [FLOOR] * N
        self.doors = []
        self.exits = []     # (名稱, 門的格子)
        self.fill(0, 0, W - 1, 0, WALL)
        self.fill(0, H - 1, W - 1, H - 1, WALL)
        self.fill(0, 0, 0, H - 1, WALL)
        self.fill(W - 1, 0, W - 1, H - 1, WALL)

    def fill(self, x0, y0, x1, y1, value):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.cell[at(x, y)] = value

    def door(self, x0, y0, x1, y1):
        self.fill(x0, y0, x1, y1, FLOOR)
        cells = [at(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
        self.doors += cells
        return cells

    def exit(self, name, x0, y0, x1, y1):
        self.exits.append((name, self.door(x0, y0, x1, y1)))


def build_school(b):
    b.fill(1, 15, 62, 15, WALL)
    b.fill(1, 20, 62, 20, WALL)
    for x in (13, 26, 30, 46):
        b.fill(x, 1, x, 14, WALL)
    for x in (13, 25, 38, 51):
        b.fill(x, 21, x, 34, WALL)
    b.fill(27, 15, 29, 15, FLOOR)       # 通往後門的小走道
    b.fill(26, 20, 37, 20, FLOOR)       # 大廳
    for x in (6, 19, 38, 54):
        b.door(x, 15, x + 1, 15)
    for x in (6, 19, 44, 57):
        b.door(x, 20, x + 1, 20)
    for x0, x1, y0 in ((2, 11, 3), (15, 24, 3), (32, 44, 3), (48, 61, 3),
                       (2, 11, 25), (15, 23, 25), (40, 49, 25), (53, 61, 25)):
        for y in range(y0, y0 + 9, 3):
            for x in range(x0, x1 + 1, 3):
                b.fill(x, y, min(x + 1, x1), y, BLOCK)
    b.exit("西側門", 0, 17, 0, 18)
    b.exit("大門", 30, 35, 33, 35)
    b.exit("東側門", 63, 17, 63, 18)
    b.exit("後門", 27, 0, 28, 0)


def build_mall(b):
    for x in range(6, 55, 8):
        b.fill(x, 4, x + 2, 13, BLOCK)
        b.fill(x, 17, x + 2, 25, BLOCK)
    for x in range(10, 51, 5):          # 收銀台
        b.fill(x, 29, x + 1, 31, BLOCK)
    b.exit("大門", 14, 35, 17, 35)
    b.exit("停車場口", 46, 35, 47, 35)
    b.exit("西側門", 0, 14, 0, 15)
    b.exit("東側門", 63, 14, 63, 15)
    b.exit("卸貨口", 52, 0, 53, 0)


def build_hall(b):
    b.fill(18, 1, 45, 5, BLOCK)         # 舞台
    for y in range(10, 29, 2):
        b.fill(6, y, 28, y, BLOCK)
        b.fill(35, y, 57, y, BLOCK)
    b.exit("正門", 30, 35, 33, 35)
    b.exit("左前門", 0, 7, 0, 8)
    b.exit("右前門", 63, 7, 63, 8)
    b.exit("左後門", 4, 35, 5, 35)
    b.exit("右後門", 58, 35, 59, 35)


# weight(x, y)：那一格有人的相對機率
VENUES = {
    "school": dict(name="學校教學樓", fire=at(47, 18), people=220, build=build_school,
                   weight=lambda x, y: 0.3 if 14 < y < 21 else 2.4 if x < 26 else 1),
    "mall": dict(name="大賣場", fire=at(40, 16), people=260, build=build_mall,
                 weight=lambda x, y: 0.5 + 4 * math.exp(-((x - 20) ** 2 + (y - 27) ** 2) / 260)),
    "hall": dict(name="演唱會場館", fire=at(52, 6), people=320, build=build_hall,
                 weight=lambda x, y: (2.5 if y < 18 else 1) if 9 < y < 30 and 5 < x < 58 else 0.05),
}


# ---------- BFS 距離場（HW9）：從門往回搜一次，所有人共用 ----------

def neighbors(p):
    """右、下、左、上，超出地圖的不算。"""
    x = p % W
    if x < W - 1:
        yield p + 1
    if p + W < N:
        yield p + W
    if x > 0:
        yield p - 1
    if p >= W:
        yield p - W


NEAR = [tuple(neighbors(p)) for p in range(N)]


def bfs_field(sources, passable):
    """回傳 d，d[p] = 從 p 走到最近的 sources 要幾步，走不到是 FAR。

    門是 0，門旁邊是 1，再外面是 2……一圈一圈往外填。
    BFS 先碰到的一定步數最少，所以每一格第一次填的數字就是最短距離。
    """
    d = [FAR] * N
    queue = deque()
    for p in sources:
        if passable(p):
            d[p] = 0
            queue.append(p)
    while queue:
        p = queue.popleft()
        for q in NEAR[p]:
            if d[q] == FAR and passable(q):
                d[q] = d[p] + 1
                queue.append(q)
    return d


class Field:
    """一個出口的距離場，加上「站在 p 時下一步可以去哪」。"""

    def __init__(self, d):
        self.d = d
        self.steps = {}

    def step(self, p):
        """(離門更近的鄰格, 其他走得通的鄰格)"""
        if p not in self.steps:
            d = self.d
            closer = tuple(q for q in NEAR[p] if d[q] < d[p])
            other = tuple(q for q in reversed(NEAR[p]) if d[p] <= d[q] < FAR)
            self.steps[p] = closer, other
        return self.steps[p]


# ---------- 情境：場地 + 火點 + 障礙 + 人 ----------

class Scenario:
    """closed：失效出口的位元遮罩；spread：濃煙幾拍前進一格。"""

    def __init__(self, venue, count, fire, spread=9, obstacles=(), closed=0, seed=1):
        self.params = (venue, count, fire, spread, tuple(obstacles), closed, seed)
        v = VENUES[venue]
        b = Builder()
        v["build"](b)
        self.cell = b.cell
        self.doors = set(b.doors)
        self.names = [name for name, _ in b.exits]
        self.exits = [cells for _, cells in b.exits]
        for p in obstacles:
            if self.cell[p] == FLOOR and p not in self.doors:
                self.cell[p] = BLOCK

        def floor(p):
            return self.cell[p] == FLOOR

        # 濃煙也用 BFS 往外擴散：fire_at[p] = 第幾拍被煙蓋住
        smoke = bfs_field([] if fire is None else [fire], floor)
        self.fire, self.spread = fire, spread
        self.fire_at = [10 ** 9 if d == FAR else d * spread for d in smoke]

        inside = bfs_field([p for cells in self.exits for p in cells], floor)
        spots = [p for p in range(N)
                 if floor(p) and inside[p] != FAR and p not in self.doors and smoke[p] > 2]
        total = list(accumulate(v["weight"](p % W, p // W) for p in spots))
        draw, used = rng(seed), {}
        while len(used) < min(count, int(len(spots) * 0.6)):
            i = bisect_right(total, draw() * total[-1])
            used[spots[min(i, len(spots) - 1)]] = True
        self.people = list(used)

        self.closed = closed
        self.open = [not closed >> i & 1 for i in range(len(self.exits))]
        self.exit_of = [-1] * N
        shut = set()
        for i, cells in enumerate(self.exits):
            for p in cells:
                if self.open[i]:
                    self.exit_of[p] = i
                else:
                    shut.add(p)
        self.walkable = [self.cell[p] == FLOOR and p not in shut for p in range(N)]
        self.base = [self._field(i, -1) for i in range(len(self.exits))]
        self._fields = {}

    def _field(self, i, until):
        """第 i 個出口的距離場，避開第 until 拍以前會有煙的格子，也不穿過別的出口。"""
        if not self.open[i]:
            return Field([FAR] * N)
        return Field(bfs_field(self.exits[i], lambda p: (
            self.walkable[p] and self.fire_at[p] > until and self.exit_of[p] in (-1, i))))

    def fields(self, epoch):
        if epoch not in self._fields:
            until = (epoch + 1) * EPOCH
            self._fields[epoch] = [self._field(i, until) for i in range(len(self.exits))]
        return self._fields[epoch]

    def with_closed(self, closed):
        """同一批人、同一場火，只換失效的出口。"""
        venue, count, fire, spread, obstacles, _, seed = self.params
        return scenario(venue, count, fire, spread, obstacles, closed, seed)


scenario = lru_cache(maxsize=40)(Scenario)


def default_scenario(venue, **changes):
    v = VENUES[venue]
    return scenario(**{"venue": venue, "count": v["people"], "fire": v["fire"], **changes})


def nearest(fields, p):
    """離 p 最近的出口編號，都走不到是 -1。"""
    best = min(range(len(fields)), key=lambda i: fields[i].d[p])
    return best if fields[best].d[p] < FAR else -1


def nearest_plan(s):
    return [nearest(s.fields(0), p) for p in s.people]


# ---------- 人群模擬：一格一人，門有通行量上限 ----------

def simulate(s, plan, seed=1, record=False):
    """plan[i] = 第 i 人被指派的出口。路被濃煙擋住時，改走還通的最近出口。"""
    draw = stream(seed).__next__
    n = len(s.people)
    pos = list(s.people)
    out, via, exposed = [-1.0] * n, [-1] * n, [False] * n
    delay, pace = [], []
    for _ in range(n):
        # 反應時間：對數常態，中位數 8 秒；步速：0.9 到 1.25 公尺／秒
        z = math.sqrt(-2 * math.log(1 - draw())) * math.cos(2 * math.pi * draw())
        delay.append(min(60, 8 * math.exp(0.5 * z)) / TICK)
        pace.append(0.72 + 0.28 * draw())

    busy = [False] * N
    for p in pos:
        busy[p] = True
    ready = [0] * N                 # 門的這一格第幾拍才能再過下一個人
    doors, exit_of, fire_at = s.doors, s.exit_of, s.fire_at
    frames = [list(pos)] if record else None
    left, t = n, 0
    while left and t < MAX_TICKS:
        t += 1
        fields = s.fields(min(t // EPOCH, 99))
        start = int(draw() * n)     # 每拍換人先走，避免編號小的人永遠優先
        turn = 1 if draw() < 0.5 else -1
        for k in range(n):
            i = (start + k * turn) % n
            p = pos[i]
            if p < 0:
                continue
            in_smoke = fire_at[p] <= t
            if in_smoke:
                exposed[i] = True
            elif t < delay[i]:
                continue            # 還沒反應過來
            if draw() > (pace[i] * 0.5 if in_smoke else pace[i]):
                continue            # 走得慢的人，有些拍沒有前進

            # 1. 決定看哪一個門的距離場
            e = plan[i]
            if e < 0 or fields[e].d[p] == FAR:
                e = nearest(fields, p)
            if e >= 0:
                field = fields[e]
            else:                   # 四周都是煙，只好穿過去
                e = plan[i]
                if e < 0 or s.base[e].d[p] == FAR:
                    e = nearest(s.base, p)
                if e < 0:
                    continue
                field = s.base[e]

            # 2. 往離門更近、而且沒有人站的鄰格走；有兩格一樣近就隨機選
            closer, other = field.step(p)
            go, ties = -1, 0
            for q in closer:
                if busy[q] or (ready[q] > t and q in doors):
                    continue
                ties += 1
                if draw() * ties < 1:
                    go = q
            if go < 0:              # 前面塞住，偶爾往旁邊讓
                for q in other:
                    if not busy[q] and not (ready[q] > t and q in doors):
                        if draw() < 0.08:
                            go = q
                        break
            if go < 0:
                continue

            # 3. 前進；走到門就算離開
            busy[p] = False
            if go in doors:
                ready[go] = t + GATE
            if exit_of[go] >= 0:
                pos[i], out[i], via[i] = -1, t * TICK, exit_of[go]
                left -= 1
            else:
                pos[i] = go
                busy[go] = True
        if record:
            frames.append(list(pos))

    times = [MAX_TICKS * TICK if o < 0 else o for o in out]
    return dict(last=max(times, default=0), mean=sum(times) / n if n else 0,
                exposed=sum(exposed), stuck=left,
                load=[via.count(i) for i in range(len(s.exits))], frames=frames)


def cost(m):
    """越低越好：最後一人離開 + 平均離開 + 每位吸到煙 10 分 + 每位未撤離 60 分。"""
    return m["last"] + m["mean"] + 10 * m["exposed"] + 60 * m["stuck"]


# ---------- 平行計算：每次模擬互不相干，可以分給多個行程 ----------

def _run(job):
    params, plan, seed = job
    m = simulate(scenario(*params), plan, seed)
    del m["frames"]
    return m


def run_all(jobs, pool=None):
    """jobs 是 (情境, 方案, 種子)；給 pool 就平行跑，順序不變。"""
    jobs = [(s.params, plan, seed) for s, plan, seed in jobs]
    return list(pool.map(_run, jobs) if pool else map(_run, jobs))


# ---------- K-Means（HW4）：用「到每個出口的步數」當特徵分組，自然會顧慮牆壁 ----------

def kmeans(s, k, seed=1):
    draw, fields, n = rng(seed), s.fields(0), len(s.people)
    usable = [i for i, is_open in enumerate(s.open) if is_open]
    X = [[min(fields[i].d[p], 200) for i in usable] for p in s.people]

    def d2(a, b):
        return sum((u - v) ** 2 for u, v in zip(a, b))

    centers = [list(X[int(draw() * n)])]        # k-means++：起始中心彼此離遠一點
    while len(centers) < min(k, n):
        w = [min(d2(x, c) for c in centers) for x in X]
        t, i = draw() * sum(w), 0
        while i < n - 1:
            t -= w[i]
            if t <= 0:
                break
            i += 1
        centers.append(list(X[i]))

    group, inertia = None, []
    for _ in range(100):
        new = [min(range(len(centers)), key=lambda j: d2(x, centers[j])) for x in X]
        inertia.append(sum(d2(x, centers[g]) for x, g in zip(X, new)))
        if new == group:
            break
        group = new
        for j in range(len(centers)):
            members = [x for x, g in zip(X, group) if g == j]
            if members:
                centers[j] = [sum(col) / len(members) for col in zip(*members)]
    # 每組的代表：最靠近中心的人，引導路線從他開始畫
    rep = [min((i for i in range(n) if group[i] == j),
               key=lambda i: d2(X[i], centers[j]), default=-1) for j in range(len(centers))]
    return dict(group=group, rep=rep, k=len(centers), inertia=inertia)


def expand(s, km, exit_of_group):
    """把「每組走哪個門」展開成「每個人走哪個門」；-1 代表這組各走各的最近出口。"""
    near = nearest_plan(s)
    return [near[i] if exit_of_group[g] < 0 else exit_of_group[g]
            for i, g in enumerate(km["group"])]


# ---------- 模擬退火（HW8）：每組該走哪個出口 ----------

def anneal(s, km, iters=600, seeds=(11, 12, 13, 14), seed=1, pool=None, progress=None):
    """progress(比例) 會在每一步被呼叫，畫面用它更新進度，也可以丟例外來中止。"""
    draw = rng(seed)
    options = [-1] + [i for i, is_open in enumerate(s.open) if is_open]
    seen = {}

    def score(groups):
        if groups not in seen:
            plan = expand(s, km, groups)
            seen[groups] = sum(map(cost, run_all([(s, plan, q) for q in seeds], pool))) / len(seeds)
        return seen[groups]

    cur = (-1,) * km["k"]           # 起點：大家都走最近的出口
    base = c = best_c = score(cur)
    best, curve, uphill = cur, [c], 0
    T, alpha = base * 0.06, 0.02 ** (1 / iters)
    for i in range(iters if len(options) > 2 else 0):
        g = int(draw() * km["k"])
        choice = [e for e in options if e != cur[g]]
        new = cur[:g] + (choice[int(draw() * len(choice))],) + cur[g + 1:]
        nc = score(new)
        # 變好一定接受；變差有時也接受，溫度越低越不肯，避免卡在普通的答案
        if nc < c or draw() < math.exp((c - nc) / T):
            uphill += nc > c
            cur, c = new, nc
        if c < best_c:
            best, best_c = cur, c
        curve.append(best_c)
        T *= alpha
        if progress:
            progress((i + 1) / iters)
    return dict(groups=best, plan=expand(s, km, best), base=base, cost=best_c,
                curve=curve, uphill=uphill, tried=len(seen))


# ---------- A*（HW9）：畫出每組的引導路線 ----------

def astar(s, start, exit_index):
    """從 start 到指定出口的最短路，回傳 (路徑, 展開幾格)。h 用曼哈頓距離。"""
    import heapq
    goal = s.exits[exit_index][0]
    gx, gy = goal % W, goal // W

    def h(p):
        return abs(p % W - gx) + abs(p // W - gy)

    def ok(p):
        return s.walkable[p] and s.fire_at[p] > EPOCH and s.exit_of[p] in (-1, exit_index)

    g, parent, done = {start: 0}, {start: -1}, set()
    heap, order = [(h(start), h(start), 0, start)], 1
    while heap:
        p = heapq.heappop(heap)[3]
        if p in done:
            continue
        done.add(p)
        if p == goal:
            path = []
            while p >= 0:
                path.append(p)
                p = parent[p]
            return path[::-1], len(done)
        for q in NEAR[p]:
            if ok(q) and g[p] + 1 < g.get(q, FAR):
                g[q], parent[q] = g[p] + 1, p
                heapq.heappush(heap, (g[q] + h(q), h(q), order, q))
                order += 1
    return [], len(done)


# ---------- 暴力列舉（HW3）：2^n 種出口失效組合全部試一遍 ----------

def exit_failures(s, seeds=(11, 12, 13), pool=None):
    full = (1 << len(s.exits)) - 1
    # 本來就關著的不重複算；全部關掉沒有意義
    masks = [m for m in range(full + 1) if not m & s.closed and m | s.closed != full]
    jobs = []
    for mask in masks:
        w = s.with_closed(mask | s.closed)
        plan = nearest_plan(w)
        jobs += [(w, plan, q) for q in seeds]
    runs, k = run_all(jobs, pool), len(seeds)
    return [dict(mask=mask, **{key: sum(m[key] for m in runs[i * k:i * k + k]) / k
                               for key in ("last", "exposed", "stuck")})
            for i, mask in enumerate(masks)]


# ---------- 蒙地卡羅（HW11）：反應時間與步速都隨機，重複很多次 ----------

def monte_carlo(s, plans, runs=200, seed0=1000, pool=None):
    """種子從 1000 開始，和退火用的 11 到 14 不重疊，才不是拿練習題當考題。"""
    result = []
    for plan in plans:
        ms = run_all([(s, plan, seed0 + i) for i in range(runs)], pool)
        result.append(dict(last=[math.inf if m["stuck"] else m["last"] for m in ms],
                           exposed=sum(m["exposed"] for m in ms) / runs,
                           stuck=sum(m["stuck"] for m in ms) / runs))
    return result


def within(times, limit):
    """在 limit 秒內全員離開的機率，以及標準誤差。"""
    p = sum(t <= limit for t in times) / len(times)
    return p, math.sqrt(p * (1 - p) / len(times))
