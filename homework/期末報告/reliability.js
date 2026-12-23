// 可靠度測試：隨機換起火點、人群、人數、濃煙速度，看分流是否仍比各走最近出口好。
// 執行：node reliability.js 場地 起始編號 結束編號（例如 node reliability.js school 0 20）
const E = require("./evac.js");
const [venue, from, to] = [process.argv[2], +process.argv[3], +process.argv[4]];
for (let i = from; i < to; i++) {
  const r = E.rng(7000 + i), v = E.VENUES[venue], cell = v.build().cell;
  let fire;
  do fire = Math.floor(r() * E.N); while (cell[fire] !== E.FLOOR);
  const s = E.makeScenario({
    venue, fire, seed: 100 + i, spread: [14, 9, 6][Math.floor(r() * 3)],
    count: Math.round(v.people * (0.6 + 0.6 * r())),
  });
  const plan = E.finish(E.anneal(s, E.kmeans(s, 10))).plan, near = E.nearestPlan(s);
  // 用規劃時沒看過的 40 組亂數評分
  const test = (p) => {
    const m = { score: 0, last: 0, smoke: 0 };
    for (let q = 0; q < 40; q++) {
      const x = E.simulate(s, p, 9000 + q);
      m.score += E.cost(x) / 40; m.last += x.last / 40; m.smoke += x.exposed / 40;
    }
    return m;
  };
  console.log(JSON.stringify({ venue, i, a: test(near), b: test(plan) }));
}
