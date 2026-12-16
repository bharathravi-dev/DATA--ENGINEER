"""Operations dashboard for the capstone, built from the warehouse marts.

    python dashboard/build_dashboard.py --day 2026-12-07

Writes results/foodrun_ops_dashboard.html: KPIs for the business day vs the day
before, the daily revenue trend, revenue by city, the checkout funnel, ratings by
cuisine, and the two panels that make a platform trustworthy: today's data checks
and how long each pipeline task took. Self-contained HTML (no internet needed).
"""
from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse" / "foodrun.duckdb"
OUT = ROOT / "results" / "foodrun_ops_dashboard.html"


def _kpis(con, day: date) -> list[dict]:
    q = """SELECT order_date, sum(net_revenue) rev, sum(delivered_orders) dlv, sum(all_orders) n,
                  sum(cancelled_orders) canc, sum(stars_sum) s, sum(ratings) r
           FROM marts.agg_daily_city WHERE order_date IN (?, ? - INTERVAL 1 DAY) GROUP BY 1"""
    rows = {r[0]: r for r in con.execute(q, [day, day]).fetchall()}
    conv = dict(con.execute("""SELECT event_date, sum(ordered) / sum(sessions) FROM marts.agg_funnel_daily
                               WHERE event_date IN (?, ? - INTERVAL 1 DAY) GROUP BY 1""", [day, day]).fetchall())
    prev_day = sorted(d for d in rows if d != day)
    cur, pre = rows.get(day), rows.get(prev_day[0]) if prev_day else None

    def k(key, label, f, fmt, better="up"):
        v = f(cur) if cur else None
        p = f(pre) if pre else None
        return {"key": key, "label": label, "value": v, "prev": p, "fmt": fmt, "better": better}
    return [
        k("net_revenue", "Net revenue", lambda r: float(r[1]), "inr"),
        k("orders", "Delivered orders", lambda r: int(r[2]), "int"),
        k("aov", "Average order value", lambda r: float(r[1]) / r[2], "inr"),
        k("cancel", "Cancellation rate", lambda r: r[4] / r[3], "pct", "down"),
        k("rating", "Average rating", lambda r: (float(r[5]) / r[6]) if r[6] else None, "stars"),
        {"key": "conv", "label": "Session conversion", "value": conv.get(day), "fmt": "pct", "better": "up",
         "prev": next((v for d, v in conv.items() if d != day), None)},
    ]


def _last_run(day: date) -> list:
    runs = sorted((ROOT / "lake" / "_runs").glob(f"{day:%Y%m%d}-*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not runs:
        return []
    out = {}
    for line in runs[-1].read_text().splitlines():
        r = json.loads(line)
        out[r["task"]] = [r["task"], r["status"], r["seconds"]]
    return list(out.values())


def build(day: date, out: Path = OUT) -> dict:
    with duckdb.connect(str(DB), read_only=True) as con:
        daily = [[str(d), float(v)] for d, v in con.execute(
            "SELECT order_date, sum(net_revenue) FROM marts.agg_daily_city WHERE order_date <= ? GROUP BY 1 ORDER BY 1",
            [day]).fetchall()]
        city = [[c, float(v)] for c, v in con.execute(
            "SELECT city, sum(net_revenue) v FROM marts.agg_daily_city WHERE order_date = ? GROUP BY 1 ORDER BY v DESC",
            [day]).fetchall()]
        f = con.execute("""SELECT sum(sessions), sum(viewed_menu), sum(added_to_cart), sum(checked_out), sum(ordered)
                           FROM marts.agg_funnel_daily WHERE event_date = ?""", [day]).fetchone()
        funnel = [[n, int(v or 0)] for n, v in zip(["Opened app", "Viewed menu", "Added to cart", "Checkout", "Ordered"], f, strict=True)]
        cuisine = [[c, round(float(v), 2)] for c, v in con.execute(
            "SELECT cuisine, avg(stars) v FROM marts.fct_orders WHERE stars IS NOT NULL GROUP BY 1 ORDER BY v DESC").fetchall()]
        has_dq = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='ops' AND table_name='dq_results'").fetchone()[0]
        dq = [list(r) for r in con.execute("""SELECT check_name, CASE WHEN passed THEN 'pass' WHEN severity='warn' THEN 'warn' ELSE 'fail' END,
                     detail FROM ops.dq_results WHERE business_day = ? ORDER BY check_name""", [day]).fetchall()] if has_dq else []
        newest = con.execute("SELECT max(placed_at) FROM marts.fct_orders").fetchone()[0]
        kpis = _kpis(con, day)
    payload = {"day": str(day), "kpis": kpis, "daily": daily, "city": city, "funnel": funnel, "cuisine": cuisine,
               "dq": dq, "runs": _last_run(day), "newest": f"{newest:%Y-%m-%d %H:%M} UTC",
               "built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    out.parent.mkdir(exist_ok=True)
    out.write_text(TEMPLATE.replace("/*DATA*/", json.dumps(payload, default=str)))
    return {"html": out.name, "days": len(daily), "checks_shown": len(dq)}


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FoodRun operations dashboard</title>
<style>
.viz-root{color-scheme:light;--page:#f9f9f9;--surface-1:#ffffff;--text-primary:#191919;--text-secondary:#666666;
  --grid:#e7e7e7;--axis:#c2c2c2;--border:rgba(11,11,11,.10);--good:#006c10;--bad:#c22c2d;
  --series-1:#257de0;--series-2:#f47230;--series-3:#00b894;--wash-1:rgba(37,125,224,.10)}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])) .viz-root{color-scheme:dark;--page:#0b0b0b;
  --surface-1:#191919;--text-primary:#efefef;--text-secondary:#9c9c9c;--grid:#303030;--axis:#474747;
  --border:rgba(255,255,255,.10);--good:#53c556;--bad:#eb6263;--series-1:#338ced;--series-2:#e76624;--series-3:#00a888;
  --wash-1:rgba(51,140,237,.12)}}
:root[data-theme="dark"] .viz-root{color-scheme:dark;--page:#0b0b0b;--surface-1:#191919;--text-primary:#efefef;
  --text-secondary:#9c9c9c;--grid:#303030;--axis:#474747;--border:rgba(255,255,255,.10);--good:#53c556;--bad:#eb6263;
  --series-1:#338ced;--series-2:#e76624;--series-3:#00a888;--wash-1:rgba(51,140,237,.12)}
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",sans-serif}
.viz-root{background:var(--page);color:var(--text-primary);min-height:100vh;padding:24px}
header{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:flex-end;justify-content:space-between;margin-bottom:16px}
h1{font-size:22px;margin:0 0 4px}
.sub{color:var(--text-secondary);font-size:13px}
.fresh{font-size:12px;color:var(--text-secondary);border:1px solid var(--border);border-radius:8px;padding:6px 10px;background:var(--surface-1)}
.fresh.stale{color:var(--bad);border-color:var(--bad)}
label{font-size:13px;color:var(--text-secondary)}
select{font:inherit;font-size:14px;padding:6px 10px;border-radius:8px;border:1px solid var(--axis);background:var(--surface-1);color:var(--text-primary)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}
.card{background:var(--surface-1);border:1px solid var(--border);border-radius:12px;padding:16px}
.kpi .label{font-size:13px;color:var(--text-secondary)}
.kpi .value{font-size:28px;font-weight:600;margin:6px 0 4px}
.kpi .delta{font-size:13px}
.delta.good{color:var(--good)} .delta.bad{color:var(--bad)} .delta.flat{color:var(--text-secondary)}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:12px}
.card h2{font-size:15px;margin:0 0 2px} .card .sub{margin-bottom:8px}
svg{display:block;width:100%;height:auto;overflow:visible}
.tick{font-size:11px;fill:var(--text-secondary);font-variant-numeric:tabular-nums}
.dlabel{font-size:12px;fill:var(--text-primary)}
.legend{display:flex;gap:16px;font-size:12px;color:var(--text-secondary);margin:4px 0 0}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
details{margin-top:8px;font-size:12px} summary{cursor:pointer;color:var(--text-secondary)}
table{border-collapse:collapse;margin-top:6px;font-variant-numeric:tabular-nums}
td,th{padding:3px 10px 3px 0;text-align:right;border-bottom:1px solid var(--grid)} td:first-child,th:first-child{text-align:left}
#tip{position:fixed;pointer-events:none;background:var(--surface-1);color:var(--text-primary);border:1px solid var(--border);
  border-radius:8px;padding:8px 10px;font-size:12px;box-shadow:0 4px 16px rgba(0,0,0,.12);display:none;z-index:10}
#tip b{font-size:13px}
.hit{fill:transparent;cursor:crosshair}
footer{margin-top:16px;font-size:12px;color:var(--text-secondary)}
.st{font-weight:600} .st.pass{color:var(--good)} .st.fail{color:var(--bad)} .st.warn{color:var(--text-primary)}
.card table{width:100%;font-size:12px} .card td{white-space:normal} .card td.st{white-space:nowrap}
</style>
</head>
<body>
<div class="viz-root">
<header>
  <div><h1>FoodRun operations dashboard</h1>
  <div class="sub" id="daylabel"></div></div>
  <div class="fresh" id="fresh"></div>
</header>
<section class="kpis" id="kpis"></section>
<section class="grid2">
  <div class="card"><h2>Daily net revenue</h2><div class="sub">Delivered orders, all cities, INR</div>
    <div id="c_daily"></div><details><summary>Table view</summary><div id="t_daily"></div></details></div>
  <div class="card"><h2>Net revenue by city</h2><div class="sub" id="citysub"></div>
    <div id="c_city"></div><details><summary>Table view</summary><div id="t_city"></div></details></div>
  <div class="card"><h2>Checkout funnel</h2><div class="sub" id="funsub"></div>
    <div id="c_funnel"></div><details><summary>Table view</summary><div id="t_funnel"></div></details></div>
  <div class="card"><h2>Average rating by cuisine</h2><div class="sub">All rated orders, 1–5 stars</div>
    <div id="c_cuisine"></div><details><summary>Table view</summary><div id="t_cuisine"></div></details></div>
  <div class="card"><h2>Data checks</h2><div class="sub">Run after every load; a failed check stops publishing</div><div id="t_dq"></div></div>
  <div class="card"><h2>Pipeline run</h2><div class="sub">Latest run for this day, seconds per task</div><div id="t_runs"></div></div>
</section>
<footer>Built from the dbt marts (agg_daily_city, agg_funnel_daily, fct_orders). Net revenue = delivered orders only.</footer>
<div id="tip" role="tooltip"></div>
</div>
<script>
const D = /*DATA*/;
const NS = "http://www.w3.org/2000/svg";
const inr = v => "₹" + Math.round(v).toLocaleString("en-IN");
const inrC = v => v >= 1e5 ? "₹" + (v/1e5).toFixed(v >= 1e6 ? 0 : 1) + "L" : v >= 1000 ? "₹" + Math.round(v/1000) + "K" : "₹" + Math.round(v);
const pct = v => (v * 100).toFixed(1) + "%";
const fmt = (f, v) => f === "inr" ? inr(v) : f === "int" ? Math.round(v).toLocaleString("en-IN") : pct(v);
const el = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
const txt = (parent, x, y, s, cls, anchor) => { const t = el("text", {x, y, class: cls || "tick", "text-anchor": anchor || "start"}, parent); t.textContent = s; return t; };
const tip = document.getElementById("tip");
function showTip(ev, rows) {
  tip.replaceChildren();
  rows.forEach(([strong, rest], i) => { const d = document.createElement("div"); const b = document.createElement("b");
    b.textContent = strong; d.appendChild(b); if (rest) d.appendChild(document.createTextNode(" " + rest)); tip.appendChild(d); });
  tip.style.display = "block";
  const x = Math.min(ev.clientX + 14, innerWidth - tip.offsetWidth - 8), y = Math.max(8, ev.clientY - tip.offsetHeight - 10);
  tip.style.left = x + "px"; tip.style.top = y + "px";
}
const hideTip = () => tip.style.display = "none";
function niceStep(v) { const p = Math.pow(10, Math.floor(Math.log10(v))); const n = v / p; return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p; }
function table(id, head, rows) {
  const t = document.createElement("table"); const tr = document.createElement("tr");
  head.forEach(h => { const th = document.createElement("th"); th.textContent = h; tr.appendChild(th); }); t.appendChild(tr);
  rows.forEach(r => { const tr = document.createElement("tr"); r.forEach(c => { const td = document.createElement("td"); td.textContent = c; tr.appendChild(td); }); t.appendChild(tr); });
  document.getElementById(id).replaceChildren(t);
}
function legend(id, items) {
  const box = document.getElementById(id); box.replaceChildren();
  items.forEach(([name, color]) => { const s = document.createElement("span"); const i = document.createElement("i"); i.style.background = color;
    s.appendChild(i); s.appendChild(document.createTextNode(name)); box.appendChild(s); });
}
const css = n => getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(n).trim();

function lineChart(id, xs, series, yfmt, tipfmt) {
  const W = 560, H = 240, L = 52, R = 70, T = 10, B = 26;
  const box = document.getElementById(id); box.replaceChildren();
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, role: "img"}, box);
  const all = series.flatMap(s => s.values.filter(v => v != null));
  const stepY = niceStep(Math.max(...all) / 4), nTicks = Math.ceil(Math.max(...all) / stepY), ymax = stepY * nTicks;
  const x = i => L + (W - L - R) * (xs.length === 1 ? 0.5 : i / (xs.length - 1));
  const y = v => T + (H - T - B) * (1 - v / ymax);
  for (let k = 0; k <= nTicks; k++) { const v = stepY * k; el("line", {x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: css(k ? "--grid" : "--axis"), "stroke-width": 1}, svg);
    txt(svg, L - 6, y(v) + 4, yfmt(v), "tick", "end"); }
  const step = Math.ceil(xs.length / 6);
  xs.forEach((d, i) => { if (i % step === 0) txt(svg, x(i), H - 8, d.slice(5), "tick", "middle"); });
  series.forEach(s => {
    let dstr = ""; s.values.forEach((v, i) => { if (v == null) return; dstr += (dstr && s.values[i-1] != null ? "L" : "M") + x(i).toFixed(1) + " " + y(v).toFixed(1); });
    el("path", {d: dstr, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round"}, svg);
    let li = s.values.length - 1; while (li > 0 && s.values[li] == null) li--;
    el("circle", {cx: x(li), cy: y(s.values[li]), r: 4, fill: s.color, stroke: css("--surface-1"), "stroke-width": 2}, svg);
    s.endY = y(s.values[li]); s.endX = x(li); s.endV = s.values[li];
  });
  const ends = series.map(s => ({s, y: s.endY})).sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i-1].y < 14) ends[i].y = ends[i-1].y + 14;
  ends.forEach(e => txt(svg, e.s.endX + 8, e.y + 4, (e.s.label ? e.s.label + " " : "") + yfmt(e.s.endV), "dlabel"));
  const cross = el("line", {y1: T, y2: H - B, stroke: css("--axis"), "stroke-width": 1, visibility: "hidden"}, svg);
  const hit = el("rect", {x: L, y: T, width: W - L - R, height: H - T - B, class: "hit", tabindex: 0}, svg);
  const move = ev => { const r = svg.getBoundingClientRect(); const px = (ev.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(xs.length - 1, Math.round((px - L) / (W - L - R) * (xs.length - 1))));
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
    showTip(ev, [[xs[i], ""], ...series.map(s => [s.values[i] == null ? "–" : tipfmt(s.values[i]), s.label])]); };
  hit.addEventListener("pointermove", move); hit.addEventListener("pointerleave", () => { cross.setAttribute("visibility", "hidden"); hideTip(); });
}

function barChart(id, rows, color, vfmt) {
  const W = 560, rowH = 36, L = 130, R = 80, H = rows.length * rowH + 8;
  const box = document.getElementById(id); box.replaceChildren();
  const svg = el("svg", {viewBox: `0 0 ${W} ${H}`, role: "img"}, box);
  const max = Math.max(...rows.map(r => r[1]));
  el("line", {x1: L, x2: L, y1: 0, y2: H - 8, stroke: css("--axis"), "stroke-width": 1}, svg);
  rows.forEach(([name, v], i) => {
    const w = (W - L - R) * v / max, y0 = i * rowH + 6, h = 22;
    txt(svg, L - 8, y0 + h / 2 + 4, name, "tick", "end");
    const p = el("path", {d: `M${L} ${y0}H${L + w - 4}a4 4 0 0 1 4 4V${y0 + h - 4}a4 4 0 0 1 -4 4H${L}Z`, fill: color}, svg);
    txt(svg, L + w + 6, y0 + h / 2 + 4, vfmt(v), "dlabel");
    const hit = el("rect", {x: L, y: y0 - 6, width: W - L, height: rowH, class: "hit", tabindex: 0}, svg);
    hit.addEventListener("pointermove", ev => showTip(ev, [[vfmt(v), name]])); hit.addEventListener("pointerleave", hideTip);
  });
}

function fmtK(k, v) { if (v == null) return "–"; return k.fmt === "inr" ? inr(v) : k.fmt === "int" ? Math.round(v).toLocaleString("en-IN") : k.fmt === "stars" ? v.toFixed(2) + " ★" : pct(v); }
function render() {
  const kp = document.getElementById("kpis"); kp.replaceChildren();
  D.kpis.forEach(k => {
    const card = document.createElement("div"); card.className = "card kpi";
    const lab = document.createElement("div"); lab.className = "label"; lab.textContent = k.label;
    const val = document.createElement("div"); val.className = "value"; val.textContent = fmtK(k, k.value);
    const del = document.createElement("div"); del.className = "delta flat";
    if (k.value != null && k.prev != null) {
      const isRate = k.fmt === "pct", ch = isRate ? (k.value - k.prev) * 100 : k.fmt === "stars" ? k.value - k.prev : (k.value / k.prev - 1) * 100;
      const flat = Math.abs(ch) < 0.05, better = k.better === "down" ? ch < 0 : ch > 0;
      del.className = "delta " + (flat ? "flat" : better ? "good" : "bad");
      del.textContent = (flat ? "■ " : ch > 0 ? "▲ " : "▼ ") + (isRate ? Math.abs(ch).toFixed(1) + " pts" : k.fmt === "stars" ? Math.abs(ch).toFixed(2) : Math.abs(ch).toFixed(1) + "%") + " vs day before";
    } else del.textContent = "no previous day";
    card.append(lab, val, del); kp.appendChild(card);
  });
  const s1 = css("--series-1");
  const inrK = v => "₹" + Math.round(v / 1000) + "K";
  lineChart("c_daily", D.daily.map(r => r[0]), [{label: "", color: s1, values: D.daily.map(r => r[1])}], inrK, inr);
  table("t_daily", ["Day", "Net revenue"], D.daily.map(r => [r[0], inr(r[1])]));
  barChart("c_city", D.city, s1, inrC);
  table("t_city", ["City", "Net revenue"], D.city.map(r => [r[0], inr(r[1])]));
  barChart("c_funnel", D.funnel, s1, v => v.toLocaleString("en-IN"));
  table("t_funnel", ["Step", "Sessions", "% of sessions"], D.funnel.map(r => [r[0], r[1].toLocaleString("en-IN"), (100 * r[1] / D.funnel[0][1]).toFixed(1) + "%"]));
  barChart("c_cuisine", D.cuisine, s1, v => v.toFixed(2) + " ★");
  table("t_cuisine", ["Cuisine", "Average stars"], D.cuisine.map(r => [r[0], r[1].toFixed(2)]));
  const dq = document.getElementById("t_dq"); table("t_dq", ["Check", "Status", "Detail"], D.dq.map(r => [r[0], r[1], r[2]]));
  dq.querySelectorAll("tr").forEach((tr, i) => { if (!i) return; const td = tr.children[1]; const s = td.textContent;
    td.className = "st " + s; td.textContent = (s === "pass" ? "✓ Pass" : s === "warn" ? "! Warn" : "✕ Fail"); tr.children[2].style.textAlign = "left"; });
  if (!D.dq.length) dq.textContent = "No checks recorded for this day yet.";
  table("t_runs", ["Task", "Status", "Seconds"], D.runs.map(r => [r[0], r[1], r[2].toFixed(1)]));
  if (!D.runs.length) document.getElementById("t_runs").textContent = "No run log yet.";
}
document.getElementById("daylabel").textContent = `Business day ${D.day} (Asia/Kolkata), compared with the day before`;
document.getElementById("citysub").textContent = `${D.day}, delivered orders, INR`;
document.getElementById("funsub").textContent = `App sessions on ${D.day}`;
document.getElementById("fresh").textContent = `Newest order ${D.newest} · built ${D.built}`;
render();
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", render);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", required=True, type=date.fromisoformat)
    print(build(ap.parse_args().day))
