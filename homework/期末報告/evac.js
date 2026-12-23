// 疏散規劃的演算法核心。瀏覽器載入後是全域變數 Evac；Node 可 require('./evac.js')。
// 單位：1 格 = 0.5 公尺，1 拍 = 0.4 秒，所以一般人每拍走 1 格 ≈ 1.25 公尺／秒。
(function (root) {
  "use strict";

  const W = 64, H = 36, N = W * H;
  const TICK = 0.4;          // 秒
  const GATE = 4;            // 每格門寬每 4 拍（1.6 秒）通過 1 人 ≈ 1.25 人／公尺／秒
  const EPOCH = 15;          // 每 15 拍依濃煙位置重算一次路線
  const MAX_TICKS = 1500;    // 10 分鐘還沒出來就算未撤離
  const FAR = 30000;
  const FLOOR = 0, WALL = 1, BLOCK = 2; // BLOCK：桌椅、貨架、障礙物
  const at = (x, y) => y * W + x;

  function rng(seed) { // mulberry32
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // ---------- 場地 ----------

  function blank() {
    const cell = new Uint8Array(N), doors = [], exits = [];
    const fill = (x0, y0, x1, y1, v) => {
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) cell[at(x, y)] = v;
    };
    fill(0, 0, W - 1, 0, WALL); fill(0, H - 1, W - 1, H - 1, WALL);
    fill(0, 0, 0, H - 1, WALL); fill(W - 1, 0, W - 1, H - 1, WALL);
    const door = (x0, y0, x1, y1) => {
      fill(x0, y0, x1, y1, FLOOR);
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) doors.push(at(x, y));
    };
    const exit = (name, x0, y0, x1, y1) => {
      const from = doors.length;
      door(x0, y0, x1, y1);
      exits.push({ name, cells: doors.slice(from) });
    };
    return { cell, doors, exits, fill, door, exit };
  }

  const VENUES = {
    school: {
      name: "學校教學樓", fire: at(47, 18), people: 220,
      build() {
        const b = blank();
        b.fill(1, 15, 62, 15, WALL); b.fill(1, 20, 62, 20, WALL);
        for (const x of [13, 26, 30, 46]) b.fill(x, 1, x, 14, WALL);
        for (const x of [13, 25, 38, 51]) b.fill(x, 21, x, 34, WALL);
        b.fill(27, 15, 29, 15, FLOOR);           // 通往後門的小走道
        b.fill(26, 20, 37, 20, FLOOR);           // 大廳
        for (const x of [6, 19, 38, 54]) b.door(x, 15, x + 1, 15);
        for (const x of [6, 19, 44, 57]) b.door(x, 20, x + 1, 20);
        for (const [x0, x1, y0] of [[2, 11, 3], [15, 24, 3], [32, 44, 3], [48, 61, 3],
          [2, 11, 25], [15, 23, 25], [40, 49, 25], [53, 61, 25]])
          for (let y = y0; y < y0 + 9; y += 3) for (let x = x0; x <= x1; x += 3) b.fill(x, y, Math.min(x + 1, x1), y, BLOCK);
        b.exit("西側門", 0, 17, 0, 18);
        b.exit("大門", 30, 35, 33, 35);
        b.exit("東側門", 63, 17, 63, 18);
        b.exit("後門", 27, 0, 28, 0);
        return b;
      },
      weight: (x, y) => (y > 14 && y < 21 ? 0.3 : x < 26 ? 2.4 : 1),
    },
    mall: {
      name: "大賣場", fire: at(40, 16), people: 260,
      build() {
        const b = blank();
        for (let x = 6; x <= 54; x += 8)
          for (const [y0, y1] of [[4, 13], [17, 25]]) b.fill(x, y0, x + 2, y1, BLOCK);
        for (let x = 10; x <= 50; x += 5) b.fill(x, 29, x + 1, 31, BLOCK); // 收銀台
        b.exit("大門", 14, 35, 17, 35);
        b.exit("停車場口", 46, 35, 47, 35);
        b.exit("西側門", 0, 14, 0, 15);
        b.exit("東側門", 63, 14, 63, 15);
        b.exit("卸貨口", 52, 0, 53, 0);
        return b;
      },
      weight: (x, y) => 0.5 + 4 * Math.exp(-((x - 20) ** 2 + (y - 27) ** 2) / 260),
    },
    hall: {
      name: "演唱會場館", fire: at(52, 6), people: 320,
      build() {
        const b = blank();
        b.fill(18, 1, 45, 5, BLOCK);             // 舞台
        for (let y = 10; y <= 28; y += 2) { b.fill(6, y, 28, y, BLOCK); b.fill(35, y, 57, y, BLOCK); }
        b.exit("正門", 30, 35, 33, 35);
        b.exit("左前門", 0, 7, 0, 8);
        b.exit("右前門", 63, 7, 63, 8);
        b.exit("左後門", 4, 35, 5, 35);
        b.exit("右後門", 58, 35, 59, 35);
        return b;
      },
      weight: (x, y) => (y > 9 && y < 30 && x > 5 && x < 58 ? 1 + (y < 18 ? 1.5 : 0) : 0.05),
    },
  };

  // ---------- BFS 距離場（HW9）：從出口往回搜一次，所有人共用 ----------

  const queue = new Int32Array(N);
  function bfsField(sources, passable) {
    const d = new Int16Array(N).fill(FAR);
    let head = 0, tail = 0;
    for (const s of sources) if (passable(s)) { d[s] = 0; queue[tail++] = s; }
    while (head < tail) {
      const p = queue[head++], x = p % W, nd = d[p] + 1;
      if (x < W - 1 && d[p + 1] === FAR && passable(p + 1)) { d[p + 1] = nd; queue[tail++] = p + 1; }
      if (p + W < N && d[p + W] === FAR && passable(p + W)) { d[p + W] = nd; queue[tail++] = p + W; }
      if (x > 0 && d[p - 1] === FAR && passable(p - 1)) { d[p - 1] = nd; queue[tail++] = p - 1; }
      if (p >= W && d[p - W] === FAR && passable(p - W)) { d[p - W] = nd; queue[tail++] = p - W; }
    }
    return d;
  }

  // ---------- 情境：場地 + 火點 + 障礙 + 人 ----------
  // closed：出口失效的位元遮罩；spread：濃煙幾拍前進一格

  function makeScenario({ venue, count, fire, spread, obstacles = [], closed = 0, seed = 1 }) {
    const v = VENUES[venue], b = v.build();
    for (const p of obstacles) if (b.cell[p] === FLOOR && !b.doors.includes(p)) b.cell[p] = BLOCK;
    const walk = (p) => b.cell[p] === FLOOR;
    const smoke = bfsField(fire === null ? [] : [fire], walk);
    const fireAt = Int32Array.from(smoke, (d) => (d === FAR ? 1e9 : d * spread));

    const r = rng(seed), spots = [], cum = [];
    let sum = 0;
    const inside = bfsField(b.exits.flatMap((e) => e.cells), walk);
    for (let p = 0; p < N; p++)
      if (walk(p) && inside[p] !== FAR && !b.doors.includes(p) && smoke[p] > 2) {
        spots.push(p); cum.push((sum += v.weight(p % W, Math.floor(p / W))));
      }
    const used = new Set();
    const n = Math.min(count, Math.floor(spots.length * 0.6));
    while (used.size < n) {
      const t = r() * sum;
      let lo = 0, hi = cum.length - 1;
      while (lo < hi) { const m = (lo + hi) >> 1; if (cum[m] <= t) lo = m + 1; else hi = m; }
      used.add(spots[lo]);
    }
    const scn = {
      cell: b.cell, doors: b.doors, exits: b.exits, people: Int32Array.from(used),
      fire, fireAt, spread, gateOf: new Uint8Array(N),
    };
    for (const p of b.doors) scn.gateOf[p] = 1;
    return withClosed(scn, closed);
  }

  // 同一批人、同一場火，只換失效的出口
  function withClosed(scn, closed) {
    const s = { ...scn, closed, fields: new Map() };
    s.open = s.exits.map((_, i) => !(closed >> i & 1));
    const shut = new Set(s.exits.flatMap((e, i) => (s.open[i] ? [] : e.cells)));
    s.exitOf = new Int8Array(N).fill(-1);
    s.exits.forEach((e, i) => { if (s.open[i]) for (const p of e.cells) s.exitOf[p] = i; });
    s.walkable = (p) => s.cell[p] === FLOOR && !shut.has(p);
    // 不能穿過別的出口走到指定出口
    s.base = s.exits.map((e, i) => bfsField(s.open[i] ? e.cells : [],
      (p) => s.walkable(p) && (s.exitOf[p] < 0 || s.exitOf[p] === i)));
    return s;
  }

  function fieldsAt(s, epoch) {
    let f = s.fields.get(epoch);
    if (!f) {
      const until = (epoch + 1) * EPOCH;
      f = s.exits.map((e, i) => bfsField(s.open[i] ? e.cells : [],
        (p) => s.walkable(p) && s.fireAt[p] > until && (s.exitOf[p] < 0 || s.exitOf[p] === i)));
      s.fields.set(epoch, f);
    }
    return f;
  }

  const nearest = (fields, p) => {
    let best = -1;
    for (let i = 0; i < fields.length; i++)
      if (fields[i][p] < FAR && (best < 0 || fields[i][p] < fields[best][p])) best = i;
    return best;
  };
  const nearestPlan = (s) => Int8Array.from(s.people, (p) => nearest(fieldsAt(s, 0), p));

  // ---------- 人群模擬：一格一人，門有通行量上限 ----------
  // plan[i] = 第 i 人被指派的出口；路被濃煙擋住時會改走還通的最近出口

  function simulate(s, plan, seed = 1, record = false) {
    const r = rng(seed), n = s.people.length;
    const pos = Int32Array.from(s.people), out = new Float64Array(n).fill(-1);
    const via = new Int8Array(n).fill(-1), exposed = new Uint8Array(n);
    const delay = new Float64Array(n), pace = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      // 反應時間：對數常態，中位數 8 秒；步速：0.9 到 1.25 公尺／秒
      const z = Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
      delay[i] = Math.min(60, 8 * Math.exp(0.5 * z)) / TICK;
      pace[i] = 0.72 + 0.28 * r();
    }
    const busy = new Uint8Array(N), ready = new Int32Array(N);
    for (const p of pos) busy[p] = 1;
    const frames = record ? [Int32Array.from(pos)] : null;
    let left = n, t = 0;
    const near = [0, 0, 0, 0];
    for (t = 1; t <= MAX_TICKS && left; t++) {
      const f = fieldsAt(s, Math.min(Math.floor(t / EPOCH), 99));
      const off = Math.floor(r() * n), dir = r() < 0.5 ? 1 : n - 1;
      for (let k = 0; k < n; k++) {
        const i = (off + k * dir) % n, p = pos[i];
        if (p < 0) continue;
        const inSmoke = s.fireAt[p] <= t;
        if (inSmoke) exposed[i] = 1;
        if (t < delay[i] && !inSmoke) continue;
        if (r() > (inSmoke ? pace[i] * 0.5 : pace[i])) continue;
        let e = plan[i], d = e >= 0 ? f[e] : null;
        if (!d || d[p] === FAR) { e = nearest(f, p); d = e >= 0 ? f[e] : null; }
        if (!d) { // 四周都是煙：只好穿過去
          e = plan[i] >= 0 && s.base[plan[i]][p] < FAR ? plan[i] : nearest(s.base, p);
          if (e < 0) continue;
          d = s.base[e];
        }
        near[0] = p + 1; near[1] = p + W; near[2] = p - 1; near[3] = p - W;
        let go = -1, side = -1, ties = 0;
        for (const q of near) {
          if (q < 0 || q >= N || d[q] === FAR || busy[q] || (s.gateOf[q] && ready[q] > t)) continue;
          if (d[q] < d[p]) { if (r() * ++ties < 1) go = q; } else side = q;
        }
        if (go < 0 && side >= 0 && r() < 0.08) go = side; // 塞住時偶爾側移
        if (go < 0) continue;
        busy[p] = 0;
        if (s.gateOf[go]) ready[go] = t + GATE;
        if (s.exitOf[go] >= 0) { pos[i] = -1; out[i] = t * TICK; via[i] = s.exitOf[go]; left--; }
        else { pos[i] = go; busy[go] = 1; }
      }
      if (record) frames.push(Int32Array.from(pos));
    }
    let last = 0, sum = 0, smoke = 0;
    const load = s.exits.map(() => 0);
    for (let i = 0; i < n; i++) {
      const o = out[i] < 0 ? MAX_TICKS * TICK : out[i];
      last = Math.max(last, o); sum += o; smoke += exposed[i];
      if (via[i] >= 0) load[via[i]]++;
    }
    return { last, mean: n ? sum / n : 0, exposed: smoke, stuck: left, load, frames };
  }

  // 目標函數：最後一人離開 + 平均離開時間 + 每位吸到煙的人罰 10 秒 + 每位未撤離罰 60 秒
  const cost = (m) => m.last + m.mean + 10 * m.exposed + 60 * m.stuck;

  // ---------- K-Means（HW4）：用「到每個出口的距離」當特徵分組，自然會顧慮牆壁 ----------

  function kmeans(s, k, seed = 1) {
    const r = rng(seed), f = fieldsAt(s, 0), n = s.people.length;
    const usable = s.exits.map((_, i) => i).filter((i) => s.open[i]);
    const X = Array.from(s.people, (p) => usable.map((i) => Math.min(f[i][p], 200)));
    const d2 = (a, b) => a.reduce((t, v, i) => t + (v - b[i]) ** 2, 0);
    const centers = [X[Math.floor(r() * n)].slice()]; // k-means++ 起始點
    while (centers.length < Math.min(k, n)) {
      const w = X.map((x) => Math.min(...centers.map((c) => d2(x, c))));
      let t = r() * w.reduce((a, b) => a + b, 0), i = 0;
      while (i < n - 1 && (t -= w[i]) > 0) i++;
      centers.push(X[i].slice());
    }
    const group = new Int8Array(n), inertia = [];
    for (let it = 0; it < 100; it++) {
      let moved = it === 0, total = 0;
      X.forEach((x, i) => {
        let b = 0;
        centers.forEach((c, j) => { if (d2(x, c) < d2(x, centers[b])) b = j; });
        if (group[i] !== b) moved = true;
        group[i] = b; total += d2(x, centers[b]);
      });
      inertia.push(total);
      if (!moved) break;
      centers.forEach((c, j) => {
        const m = X.filter((_, i) => group[i] === j);
        if (m.length) c.forEach((_, q) => { c[q] = m.reduce((a, x) => a + x[q], 0) / m.length; });
      });
    }
    // 每組的代表：最靠近中心的人
    const rep = centers.map((c, j) => {
      let b = -1;
      for (let i = 0; i < n; i++) if (group[i] === j && (b < 0 || d2(X[i], c) < d2(X[b], c))) b = i;
      return b;
    });
    return { group, rep, k: centers.length, inertia };
  }

  // exitOfGroup[g] = 出口編號；-1 代表這組不改道，各走各的最近出口
  const expand = (s, km, exitOfGroup) => {
    const near = nearestPlan(s);
    return Int8Array.from(km.group, (g, i) => (exitOfGroup[g] < 0 ? near[i] : exitOfGroup[g]));
  };

  // ---------- 模擬退火（HW8）：每組該走哪個出口 ----------
  // generator：每評估一個方案就 yield 一次，畫面才能更新進度

  function* anneal(s, km, { iters = 600, seeds = [11, 12, 13, 14], seed = 1 } = {}) {
    const r = rng(seed);
    const options = [-1, ...s.exits.map((_, i) => i).filter((i) => s.open[i])];
    const evalPlan = (plan) => seeds.reduce((t, q) => t + cost(simulate(s, plan, q)), 0) / seeds.length;
    let cur = Array(km.k).fill(-1); // 起點：大家都走最近的出口
    const seen = new Map();
    const score = (a) => {
      const key = a.join();
      if (!seen.has(key)) seen.set(key, evalPlan(expand(s, km, a)));
      return seen.get(key);
    };
    const base = score(cur);
    let c = base, best = cur, bestC = c, T = base * 0.06;
    const alpha = Math.pow(0.02, 1 / iters), curve = [bestC];
    let uphill = 0;
    for (let i = 0; i < iters && options.length > 2; i++, T *= alpha) {
      const next = cur.slice(), g = Math.floor(r() * km.k);
      const choice = options.filter((e) => e !== cur[g]);
      next[g] = choice[Math.floor(r() * choice.length)];
      const nc = score(next);
      if (nc < c || r() < Math.exp((c - nc) / T)) { if (nc > c) uphill++; cur = next; c = nc; }
      if (c < bestC) { best = cur; bestC = c; }
      curve.push(bestC);
      yield (i + 1) / iters;
    }
    return { groups: best, plan: expand(s, km, best), base, cost: bestC, curve, uphill, tried: seen.size };
  }

  // ---------- A*（HW9）：畫出每組的引導路線 ----------

  function astar(s, start, exit) {
    const goal = s.exits[exit].cells[0], gx = goal % W, gy = Math.floor(goal / W);
    const h = (p) => Math.abs((p % W) - gx) + Math.abs(Math.floor(p / W) - gy);
    const until = EPOCH;
    const ok = (p) => s.walkable(p) && s.fireAt[p] > until && (s.exitOf[p] < 0 || s.exitOf[p] === exit);
    const g = new Map([[start, 0]]), parent = new Map([[start, -1]]), closed = new Set();
    const heap = [[h(start), h(start), 0, start]];
    const less = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
    let order = 1, expanded = 0;
    const push = (v) => {
      let i = heap.push(v) - 1;
      while (i && less(heap[i], heap[(i - 1) >> 1]) < 0) {
        const j = (i - 1) >> 1; [heap[i], heap[j]] = [heap[j], heap[i]]; i = j;
      }
    };
    const pop = () => {
      const top = heap[0], end = heap.pop();
      if (heap.length) {
        heap[0] = end;
        for (let i = 0; ;) {
          let j = 2 * i + 1;
          if (j >= heap.length) break;
          if (j + 1 < heap.length && less(heap[j + 1], heap[j]) < 0) j++;
          if (less(heap[i], heap[j]) <= 0) break;
          [heap[i], heap[j]] = [heap[j], heap[i]]; i = j;
        }
      }
      return top;
    };
    while (heap.length) {
      const p = pop()[3];
      if (closed.has(p)) continue;
      closed.add(p); expanded++;
      if (p === goal) {
        const path = [];
        for (let q = p; q >= 0; q = parent.get(q)) path.push(q);
        return { path: path.reverse(), expanded };
      }
      const x = p % W;
      for (const q of [x < W - 1 ? p + 1 : -1, p + W < N ? p + W : -1, x ? p - 1 : -1, p - W]) {
        if (q < 0 || !ok(q)) continue;
        const c = g.get(p) + 1;
        if (c < (g.get(q) ?? Infinity)) { g.set(q, c); parent.set(q, p); push([c + h(q), h(q), order++, q]); }
      }
    }
    return { path: [], expanded };
  }

  // ---------- 暴力列舉（HW3）：2^n 種出口失效組合全部試一遍 ----------

  function* exitFailures(s, seeds = [11, 12, 13]) {
    const m = s.exits.length, rows = [];
    for (let mask = 0; mask < 1 << m; mask++) {
      const closed = mask | s.closed;
      if (mask & s.closed || closed === (1 << m) - 1) continue; // 本來就關著的不重複算，全關無意義
      const w = withClosed(s, closed), plan = nearestPlan(w);
      const runs = seeds.map((q) => simulate(w, plan, q));
      const avg = (key) => runs.reduce((t, x) => t + x[key], 0) / runs.length;
      rows.push({ mask, last: avg("last"), exposed: avg("exposed"), stuck: avg("stuck") });
      yield (mask + 1) / (1 << m);
    }
    return rows;
  }

  // ---------- 蒙地卡羅（HW11）：反應時間與步速都隨機，重複很多次 ----------

  function* monteCarlo(s, plans, runs = 200, seed0 = 1000) { // 種子與退火用的不重疊
    const res = plans.map(() => ({ last: [], exposed: 0, stuck: 0 }));
    for (let i = 0; i < runs; i++) {
      plans.forEach((plan, j) => {
        const m = simulate(s, plan, seed0 + i);
        res[j].last.push(m.stuck ? Infinity : m.last);
        res[j].exposed += m.exposed / runs; res[j].stuck += m.stuck / runs;
      });
      yield (i + 1) / runs;
    }
    return res;
  }
  function within(times, limit) { // 機率與標準誤差
    const p = times.filter((t) => t <= limit).length / times.length;
    return { p, se: Math.sqrt((p * (1 - p)) / times.length) };
  }

  const finish = (gen) => { let x; do x = gen.next(); while (!x.done); return x.value; };

  const Evac = {
    W, H, N, TICK, EPOCH, FAR, FLOOR, WALL, BLOCK, VENUES, at, rng, bfsField, makeScenario, withClosed,
    fieldsAt, nearestPlan, simulate, cost, kmeans, expand, anneal, astar, exitFailures, monteCarlo, within, finish,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = Evac;
  else root.Evac = Evac;
})(typeof window !== "undefined" ? window : globalThis);
