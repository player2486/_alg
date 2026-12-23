"""緊急疏散模擬的視窗程式。執行：python main.py"""

import os
import queue
import threading
import tkinter as tk
from concurrent.futures import ProcessPoolExecutor
from tkinter import ttk

import evac as E

PX = 9                                          # 一格畫幾個像素
COLORS = ["#0072b2", "#e69f00", "#9b4dca", "#009e73", "#cc3d7a"]   # 每個出口一色
FLOOR_COLOR = {E.FLOOR: "#ffffff", E.WALL: "#22352d", E.BLOCK: "#d5ded9"}
BG, INK, SOFT, GREEN, RED = "#fbfdfb", "#14211b", "#7d8a83", "#00704a", "#c0390b"
FONT = "Microsoft JhengHei"
SPREADS = {"慢": 14, "中": 9, "快": 6}
TOOLS = {"放火點": "點平面圖換起火點。圓點顏色代表那個人要去的出口。",
         "放障礙": "點地板放障礙物，再點一次移除。",
         "關出口": "點出口或它旁邊讓它失效，再點一次恢復。"}


class Cancelled(Exception):
    """使用者改了設定，算到一半的結果不用了。"""


def center(p):
    return (p % E.W + 0.5) * PX, (p // E.W + 0.5) * PX


class MapView:
    """一張平面圖：底圖只畫一次，播放時只更新人和濃煙。"""

    def __init__(self, parent, title, on_click):
        self.frame = tk.Frame(parent, bg=BG)
        self.title = title
        self.label = tk.Label(self.frame, bg=BG, fg=INK, font=(FONT, 12, "bold"), anchor="w")
        self.label.pack(fill="x")
        self.canvas = tk.Canvas(self.frame, width=E.W * PX, height=E.H * PX, highlightthickness=0)
        self.canvas.pack()
        self.canvas.bind("<Button-1>", on_click)
        self.sim = None

    def status(self, text):
        self.label["text"] = f"{self.title}　{text}"

    def load(self, s, sim, plan, guides=()):
        """sim 是 None 時只畫出人的起始位置。"""
        c = self.canvas
        c.delete("all")
        self.s, self.sim, self.guides = s, sim, []
        for p in range(E.N):
            x, y = p % E.W * PX, p // E.W * PX
            i = next((k for k, cells in enumerate(s.exits) if p in cells), -1)
            color = FLOOR_COLOR[s.cell[p]] if i < 0 else COLORS[i] if s.open[i] else RED
            if color != "#ffffff":
                c.create_rectangle(x, y, x + PX, y + PX, fill=color, width=0)
        c["bg"] = "#ffffff"
        # 濃煙：先依時間排好並藏起來，播放到那一拍才顯示
        self.smoke = []
        for t, p in sorted((t, p) for p, t in enumerate(s.fire_at) if t < 10 ** 9):
            x, y = p % E.W * PX, p // E.W * PX
            self.smoke.append((t, c.create_rectangle(
                x, y, x + PX, y + PX, fill="#aca9a6", width=0, state="hidden")))
        self.shown = 0
        for exit_index, path in guides:
            line = c.create_line(*[v for p in path for v in center(p)],
                                 fill=COLORS[exit_index], width=4, stipple="gray50")
            self.guides.append((min(s.fire_at[p] for p in path), line))
        self.dots = []
        for i in range(len(s.people)):
            color = COLORS[plan[i]] if plan and plan[i] >= 0 else SOFT
            self.dots.append(c.create_oval(0, 0, 0, 0, fill=color, width=0))
        if s.fire is not None:
            x, y = center(s.fire)
            c.create_polygon(x, y - 17, x + 11, y + 4, x + 6, y + 12, x - 6, y + 12, x - 11, y + 4,
                             fill="#e8450f", smooth=True)
        for i, cells in enumerate(s.exits):
            x = sum(center(p)[0] for p in cells) / len(cells)
            y = sum(center(p)[1] for p in cells) / len(cells)
            text = s.names[i] + ("" if s.open[i] else " 失效")
            half = len(text) * 7 + 4
            x = min(max(x, half + 10), E.W * PX - half - 10)
            y = 22 if y < 20 else E.H * PX - 22 if y > E.H * PX - 20 else y - 24
            c.create_rectangle(x - half, y - 10, x + half, y + 10, width=0,
                               fill=COLORS[i] if s.open[i] else RED)
            c.create_text(x, y, text=text, fill="white", font=(FONT, 10, "bold"))
        self.show(0)

    def show(self, tick):
        c = self.canvas
        while self.shown < len(self.smoke) and self.smoke[self.shown][0] <= tick:
            c.itemconfigure(self.smoke[self.shown][1], state="normal")
            self.shown += 1
        while self.shown and self.smoke[self.shown - 1][0] > tick:
            self.shown -= 1
            c.itemconfigure(self.smoke[self.shown][1], state="hidden")
        for blocked_at, line in self.guides:     # 路線被煙蓋住就不再引導
            c.itemconfigure(line, state="hidden" if blocked_at <= tick else "normal")
        frames = self.sim["frames"] if self.sim else [self.s.people]
        inside = 0
        for dot, p in zip(self.dots, frames[min(tick, len(frames) - 1)]):
            if p < 0:
                c.coords(dot, -9, -9, -9, -9)
                continue
            inside += 1
            x, y = center(p)
            c.coords(dot, x - 4, y - 4, x + 4, y + 4)
        if self.sim:
            self.status(f"還有 {inside} 人在裡面" if inside else f"{self.sim['last']:.0f} 秒全員離開")


class App:
    def __init__(self, root, pool):
        self.root, self.pool = root, pool
        self.jobs, self.events = queue.Queue(), queue.Queue()
        self.job_id, self.tick, self.length, self.playing = 0, 0.0, 0, False
        self.timer = self.result = self.scn = None
        root.title("緊急疏散模擬")
        root.configure(bg=BG, padx=14, pady=8)
        root.option_add("*Font", (FONT, 10))
        self.build_controls()
        maps = tk.Frame(root, bg=BG)
        maps.pack()
        self.left = MapView(maps, "各走最近出口", self.click)
        self.right = MapView(maps, "演算法分流", self.click)
        self.left.frame.pack(side="left", padx=(0, 12))
        self.right.frame.pack(side="left")
        self.build_player()
        self.build_report()
        threading.Thread(target=self.worker, daemon=True).start()
        self.load("school")
        self.poll()

    # ---------- 版面 ----------

    def build_controls(self):
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", pady=(0, 4))

        def text(s):
            tk.Label(bar, text=s, bg=BG, fg=INK).pack(side="left", padx=(10, 4))

        text("場地")
        self.venue = ttk.Combobox(bar, state="readonly", width=11,
                                  values=[v["name"] for v in E.VENUES.values()])
        self.venue.pack(side="left")
        self.venue.bind("<<ComboboxSelected>>",
                        lambda _: self.load(list(E.VENUES)[self.venue.current()]))
        text("人數")
        self.count = tk.Scale(bar, from_=40, to=400, resolution=20, orient="horizontal",
                              length=150, bg=BG, highlightthickness=0, command=self.set_count)
        self.count.pack(side="left")
        text("濃煙")
        self.spread = ttk.Combobox(bar, state="readonly", width=4, values=list(SPREADS))
        self.spread.set("中")
        self.spread.pack(side="left")
        self.spread.bind("<<ComboboxSelected>>",
                         lambda _: self.change(spread=SPREADS[self.spread.get()]))
        text("點地圖")
        self.tool = tk.StringVar(value="放火點")
        for name in TOOLS:
            ttk.Radiobutton(bar, text=name, value=name, variable=self.tool, style="Toolbutton",
                            command=self.hint).pack(side="left", padx=1)
        ttk.Button(bar, text="還原", command=lambda: self.load(self.cfg["venue"])).pack(side="right")
        ttk.Button(bar, text="換一批人",
                   command=lambda: self.change(seed=self.cfg["seed"] + 1)).pack(side="right", padx=4)
        self.note = tk.Label(self.root, bg=BG, fg=SOFT, anchor="w")
        self.note.pack(fill="x")
        self.hint()

    def build_player(self):
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", pady=6)
        self.play_button = ttk.Button(bar, text="播放", width=6, state="disabled",
                                      command=lambda: self.play(not self.playing))
        self.play_button.pack(side="left")
        self.clock = tk.Label(bar, bg=BG, fg=INK, width=7, font=(FONT, 11, "bold"))
        self.speed = ttk.Combobox(bar, state="readonly", width=6, values=["4 倍", "8 倍", "16 倍"])
        self.speed.set("8 倍")
        self.speed.pack(side="right")
        self.clock.pack(side="right")
        self.time = ttk.Scale(bar, from_=0, to=1, command=self.seek)
        self.time.pack(side="left", fill="x", expand=True, padx=8)

    def build_report(self):
        self.progress = ttk.Progressbar(self.root, maximum=1)
        self.progress.pack(fill="x")
        self.headline = tk.Label(self.root, bg=BG, fg=GREEN, font=(FONT, 13, "bold"), anchor="w")
        self.headline.pack(fill="x", pady=4)
        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x")
        self.tables = {}
        for key, columns, widths in (
                ("sum", ("重跑 200 次平均", "最近", "分流"), (130, 62, 62)),
                ("load", ("各出口離開人數", "最近", "分流"), (105, 50, 50)),
                ("fail", ("出口失效（各走最近）", "最後離開", "吸到煙"), (150, 72, 60))):
            t = ttk.Treeview(row, columns=columns, show="headings", height=6, selectmode="none")
            for name, width in zip(columns, widths):
                t.heading(name, text=name)
                t.column(name, width=width, anchor="w" if name == columns[0] else "e")
            t.pack(side="left", padx=(0, 10))
            self.tables[key] = t
        box = tk.Frame(row, bg=BG)
        box.pack(side="left", fill="both", expand=True)
        self.chance = tk.Label(box, bg=BG, fg=INK, anchor="w")
        self.chance.pack(fill="x")
        self.hist = tk.Canvas(box, height=84, width=300, bg=BG, highlightthickness=0)
        self.hist.pack(fill="x")
        self.limit = tk.Scale(box, orient="horizontal", bg=BG, highlightthickness=0, showvalue=False,
                              command=lambda _: self.draw_hist())
        self.limit.pack(fill="x")

    # ---------- 操作 ----------

    def hint(self, text=None):
        self.note["text"] = text or TOOLS[self.tool.get()]

    def load(self, venue):
        v = E.VENUES[venue]
        self.venue.set(v["name"])
        self.cfg = dict(venue=venue, count=v["people"], fire=v["fire"], obstacles=(), closed=0,
                        seed=1, spread=SPREADS[self.spread.get()])
        self.count.set(v["people"])
        self.change()

    def set_count(self, value):
        if int(value) != self.cfg["count"]:
            self.change(count=int(value))

    def change(self, **changes):
        """設定改了：等 0.3 秒沒有再動，才重新規劃。"""
        self.cfg.update(changes)
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(300, self.replan)

    def click(self, event):
        x = min(max(event.x // PX, 0), E.W - 1)
        y = min(max(event.y // PX, 0), E.H - 1)
        p, s, tool = E.at(x, y), self.scn, self.tool.get()
        if s is None:
            return
        on_floor = s.cell[p] == E.FLOOR and p not in s.doors
        if tool == "關出口":
            d, i = min((abs(q % E.W - x) + abs(q // E.W - y), i)
                       for i, cells in enumerate(s.exits) for q in cells)
            closed = self.cfg["closed"] ^ 1 << i
            if d > 7:
                return
            if closed == (1 << len(s.exits)) - 1:
                return self.hint("至少要留一個出口。")
            self.change(closed=closed)
        elif tool == "放障礙":
            old = self.cfg["obstacles"]
            if p in old:
                self.change(obstacles=tuple(q for q in old if q != p))
            elif on_floor and p != self.cfg["fire"]:
                self.change(obstacles=old + (p,))
        elif on_floor:
            self.change(fire=p)
        else:
            return self.hint("起火點要放在空地上。")
        self.hint()

    def play(self, on):
        if on and self.tick >= self.length:
            self.tick = 0
        started = on and not self.playing
        self.playing = on
        self.play_button["text"] = "暫停" if on else "播放"
        if started:
            self.advance()

    def advance(self):
        if not self.playing:
            return
        self.tick = min(self.length, self.tick + 0.04 / E.TICK * int(self.speed.get().split()[0]))
        self.time.set(self.tick)        # 會呼叫 seek 重畫
        if self.tick >= self.length:
            return self.play(False)
        self.root.after(40, self.advance)

    def seek(self, value):
        self.tick = float(value)
        for view in (self.left, self.right):
            if view.sim:
                view.show(round(self.tick))
        self.clock["text"] = f"{self.tick * E.TICK:.0f} 秒"

    # ---------- 計算：在另一個執行緒跑，視窗才不會卡住 ----------

    def replan(self):
        self.timer = self.result = None
        self.job_id += 1
        self.play(False)
        self.play_button["state"] = "disabled"
        self.progress["value"] = 0
        self.headline["text"] = "規劃中…"
        self.chance["text"] = ""
        self.hist.delete("all")
        for t in self.tables.values():
            t.delete(*t.get_children())
        self.jobs.put((self.job_id, dict(self.cfg)))

    def worker(self):
        while True:
            job, cfg = self.jobs.get()

            def send(kind, data):
                if job != self.job_id:
                    raise Cancelled
                self.events.put((job, kind, data))

            try:
                self.compute(cfg, send)
            except Cancelled:
                pass
            except Exception as error:      # 出錯要讓使用者看到，不能只停在「規劃中」
                self.events.put((job, "error", error))

    def compute(self, cfg, send):
        s = E.scenario(**cfg)
        near = E.nearest_plan(s)
        a = E.simulate(s, near, 11, record=True)
        send("near", (s, near, a))
        km = E.kmeans(s, 10)
        sa = E.anneal(s, km, pool=self.pool, progress=lambda v: send("progress", v * 0.8))
        b = E.simulate(s, sa["plan"], 11, record=True)
        guides = []
        for who, exit_index in zip(km["rep"], sa["groups"]):
            if who >= 0 and exit_index >= 0:    # 只畫有改道的組
                path, _ = E.astar(s, s.people[who], exit_index)
                if len(path) > 1:
                    guides.append((exit_index, path))
        send("plan", (sa, b, guides))
        fail = E.exit_failures(s, pool=self.pool)
        send("progress", 0.9)
        send("report", (fail, E.monte_carlo(s, [near, sa["plan"]], pool=self.pool)))

    def poll(self):
        try:
            while True:
                job, kind, data = self.events.get_nowait()
                if job == self.job_id:
                    getattr(self, "on_" + kind)(data)
        except queue.Empty:
            pass
        self.root.after(40, self.poll)

    def on_progress(self, value):
        self.progress["value"] = value

    def on_error(self, error):
        self.headline["text"] = f"計算失敗：{error}"

    def on_near(self, data):
        self.scn, self.near, self.sim_a = data
        self.tick = 0
        self.left.load(self.scn, self.sim_a, self.near)
        self.right.load(self.scn, None, None)
        self.right.status("計算中…")
        self.clock["text"] = "0 秒"

    def on_plan(self, data):
        self.sa, self.sim_b, guides = data
        self.right.load(self.scn, self.sim_b, self.sa["plan"], guides)
        self.length = max(len(self.sim_a["frames"]), len(self.sim_b["frames"])) - 1
        self.time["to"] = self.length
        self.time.set(0)
        self.play_button["state"] = "normal"
        for name, x, y in zip(self.scn.names, self.sim_a["load"], self.sim_b["load"]):
            self.tables["load"].insert("", "end", values=(name, x, y))
        self.play(True)

    def on_report(self, data):
        fail, self.result = data
        self.progress["value"] = 1
        cap = E.MAX_TICKS * E.TICK
        a, b = [sum(min(t, cap) for t in m["last"]) / len(m["last"]) for m in self.result]
        x, y = [m["exposed"] for m in self.result]
        put = self.tables["sum"].insert
        put("", "end", values=("最後一人離開", f"{a:.0f} 秒", f"{b:.0f} 秒"))
        put("", "end", values=("吸到煙", f"{x:.1f} 人", f"{y:.1f} 人"))
        put("", "end", values=("未撤離", *(f"{m['stuck']:.1f} 人" for m in self.result)))
        if max(self.sa["groups"]) < 0:
            self.headline["text"] = "這個情境下，各走最近的出口就是找到的最好做法。"
        else:
            faster = "時間差不多" if abs(a - b) < 0.5 else f"{'快' if a > b else '慢'} {abs(a - b):.0f} 秒"
            smoke = "吸到煙的人數差不多" if abs(x - y) < 0.5 else f"{'少' if x > y else '多'} {abs(x - y):.0f} 人吸到煙"
            self.headline["text"] = f"分流後，最後一人離開{faster}，{smoke}。"
        fail.sort(key=lambda r: -(r["last"] + 10 * r["exposed"] + 60 * r["stuck"]))
        for size, most in ((1, 5), (2, 3)):
            for r in [r for r in fail if r["mask"].bit_count() == size][:most]:
                name = "＋".join(n for i, n in enumerate(self.scn.names) if r["mask"] >> i & 1)
                last = f"{r['stuck']:.0f} 人受困" if r["stuck"] >= 0.5 else f"{r['last']:.0f} 秒"
                self.tables["fail"].insert("", "end", values=(name, last, f"{r['exposed']:.0f} 人"))
        times = [t for m in self.result for t in m["last"] if t < cap] or [60]
        self.limit.configure(from_=int(min(times)) - 5, to=int(max(times)) + 5)
        self.limit.set(round((a + b) / 2))
        self.draw_hist()

    def draw_hist(self):
        if not self.result:
            return
        c, lo, hi, limit = self.hist, self.limit["from"], self.limit["to"], self.limit.get()
        c.delete("all")
        w, h, bins = c.winfo_width(), 84, 30
        counts = [[0] * bins for _ in self.result]
        for row, m in zip(counts, self.result):
            for t in m["last"]:
                if t <= hi:
                    row[min(bins - 1, int((t - lo) / (hi - lo) * bins))] += 1
        top = max(max(row) for row in counts) or 1
        for row, color, shift in zip(counts, ("#b5beb9", GREEN), (0, 0.45)):
            for i, v in enumerate(row):
                if v:
                    x = (i + shift) * w / bins
                    c.create_rectangle(x, h - v / top * (h - 6), x + w / bins * 0.45, h, fill=color, width=0)
        x = (limit - lo) / (hi - lo) * w
        c.create_line(x, 0, x, h, fill=RED, width=2)
        p, q = [E.within(m["last"], limit)[0] for m in self.result]
        self.chance["text"] = f"{limit:.0f} 秒內全員離開的機率：最近 {p:.0%}，分流 {q:.0%}"


def main():
    # 留兩個核心給畫面和其他程式
    with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) - 2))) as pool:
        root = tk.Tk()
        app = App(root, pool)

        def close():
            app.job_id = -1         # 讓計算中的執行緒停下來
            root.destroy()

        root.protocol("WM_DELETE_WINDOW", close)
        root.mainloop()
        pool.shutdown(cancel_futures=True)


if __name__ == "__main__":
    main()
