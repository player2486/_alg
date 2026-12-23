// 執行：node test.js（全部）
const E = require("./evac.js");
const assert = require("node:assert/strict");
const only = process.argv[2]; // 可只跑部分測試：node test.js 演唱會
const check = (name, fn) => { if (only && !name.includes(only)) return; const info = fn(); console.log("通過", name, info ?? ""); };
const make = (venue, o = {}) => E.makeScenario({
  venue, count: E.VENUES[venue].people, fire: E.VENUES[venue].fire, spread: 9, ...o });

check("每個場地：所有人都走得到每個開放的出口（無火時）", () => {
  for (const v in E.VENUES) {
    const s = make(v, { fire: null });
    for (const p of s.people) for (const f of s.base) assert.ok(f[p] < E.FAR, v);
  }
});
check("A* 與 BFS 路徑等長，且相鄰、不穿牆", () => {
  let a = 0, b = 0;
  for (const v in E.VENUES) {
    const s = make(v), f = E.fieldsAt(s, 0);
    for (const p of s.people) s.exits.forEach((x, e) => {
      const r = E.astar(s, p, e);
      // 距離場以整個門為目標、A* 以門的第一格為目標，差距不超過門寬
      if (f[e][p] === E.FAR) return assert.equal(r.path.length, 0);
      const d = r.path.length - 1 - f[e][p];
      assert.ok(d >= 0 && d < x.cells.length);
      r.path.forEach((q, i) => {
        assert.equal(s.cell[q], E.FLOOR);
        if (i) assert.ok([1, E.W].includes(Math.abs(q - r.path[i - 1])));
      });
      a += r.expanded; b += E.bfsField([p], s.walkable).reduce((n, d2) => n + (d2 <= f[e][p]), 0);
    });
  }
  return `A* 平均只展開 BFS 的 ${(a / b * 100).toFixed(0)}%`;
});
check("模擬守恆：離開 + 未撤離 = 總人數；同格不重疊；同種子可重現", () => {
  for (const v in E.VENUES) {
    const s = make(v), m = E.simulate(s, E.nearestPlan(s), 5, true);
    assert.equal(m.load.reduce((x, y) => x + y, 0) + m.stuck, s.people.length);
    for (const f of m.frames) { const q = [...f].filter((p) => p >= 0); assert.equal(new Set(q).size, q.length); }
    assert.equal(E.simulate(s, E.nearestPlan(s), 5).last, m.last);
  }
});
check("K-Means：誤差平方和只降不升", () => {
  for (const v in E.VENUES) for (let q = 1; q < 6; q++) {
    const { inertia } = E.kmeans(make(v), 8, q);
    inertia.forEach((x, i) => i && assert.ok(x <= inertia[i - 1] + 1e-6));
  }
});
check("模擬退火對照窮舉最佳解（4 組 × 5 選項 = 625 種）", () => {
  const s = make("school", { count: 120 }), km = E.kmeans(s, 4), seeds = [11, 12];
  let best = Infinity;
  for (let m = 0; m < 625; m++) {
    const plan = E.expand(s, km, [m % 5, Math.floor(m / 5) % 5, Math.floor(m / 25) % 5, Math.floor(m / 125)].map((e) => e - 1));
    best = Math.min(best, (E.cost(E.simulate(s, plan, 11)) + E.cost(E.simulate(s, plan, 12))) / 2);
  }
  const r = E.finish(E.anneal(s, km, { seeds }));
  assert.ok(Math.min(...r.curve) <= best * 1.03);
  return `退火 ${Math.min(...r.curve).toFixed(1)}，最佳 ${best.toFixed(1)}`;
});
for (const v in E.VENUES) check(`完整流程：${E.VENUES[v].name}`, () => {
  const t0 = performance.now(), s = make(v), km = E.kmeans(s, 10);
  const r = E.finish(E.anneal(s, km)), t1 = performance.now();
  const rows = E.finish(E.exitFailures(s)), t2 = performance.now();
  assert.equal(rows.length, 2 ** s.exits.length - 1);
  const mc = E.finish(E.monteCarlo(s, [E.nearestPlan(s), r.plan], 100)), t3 = performance.now();
  const avg = (a) => (a.last.reduce((x, y) => x + y, 0) / a.last.length).toFixed(1);
  assert.ok(r.cost <= r.base);
  return `\n   最近出口 ${avg(mc[0])} 秒 / 吸煙 ${mc[0].exposed.toFixed(1)} 人 → 分流 ${avg(mc[1])} 秒 / ${mc[1].exposed.toFixed(1)} 人` +
    `（退火 ${(t1 - t0).toFixed(0)} ms，列舉 ${(t2 - t1).toFixed(0)} ms，蒙地卡羅 ${(t3 - t2).toFixed(0)} ms）`;
});
