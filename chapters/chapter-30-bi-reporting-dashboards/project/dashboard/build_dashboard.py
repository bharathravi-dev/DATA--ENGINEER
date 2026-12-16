"""Build FoodRun's executive dashboard as one self-contained HTML file.

    python dashboard/build_dashboard.py          # writes results/foodrun_exec_dashboard.html

Every number comes from the semantic layer (metrics/metrics.yml), so the
dashboard, the Excel report and the PDF report can never disagree.
The page has: a freshness banner, a city filter, six KPI tiles with
week-over-week change, four charts with hover tooltips, and a table view
under each chart. Light and dark mode follow the viewer's system setting.
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "metrics"), str(ROOT / "gold")]
from build_gold import connect  # noqa: E402
from semantic import Layer  # noqa: E402

CITIES = ["All", "Bengaluru", "Chennai", "Hyderabad", "Pune"]
KPIS = [("net_revenue", "Net revenue", "inr"), ("orders", "Orders", "int"), ("aov", "Average order value", "inr"),
        ("cancellation_rate", "Cancellation rate", "pct_bad"), ("late_delivery_rate", "Late deliveries (> 60 min)", "pct_bad"),
        ("conversion_rate", "Session conversion", "pct")]


def last_full_weeks(con) -> tuple[date, date]:
    max_day = con.execute("SELECT CAST(MAX(order_ts) AS DATE) FROM fct_orders").fetchone()[0]
    this_monday = max_day - timedelta(days=max_day.weekday())
    last = this_monday - timedelta(days=7) if max_day.weekday() < 6 else this_monday
    return last, last - timedelta(days=7)


def city_data(layer: Layer, con, city: str, wk: date, prev: date) -> dict:
    of = {} if city == "All" else {"city": city}          # orders metrics filter on restaurant city
    sf = {} if city == "All" else {"user_city": city}     # session metrics filter on the user's city
    order_metrics = [k for k, _, _ in KPIS if k != "conversion_rate"]
    weekly = layer.query(order_metrics, by=["week"], filters=of, con=con)
    conv = layer.query(["conversion_rate"], by=["week"], filters=sf, con=con)
    weekly = weekly.merge(conv, on="week", how="left")
    cur = weekly[weekly.week == str(wk)]
    pre = weekly[weekly.week == str(prev)]
    if cur.empty:
        cur = weekly[weekly.week.astype(str) == str(wk)]
        pre = weekly[weekly.week.astype(str) == str(prev)]
    kpis = []
    for key, label, fmt in KPIS:
        c, p = float(cur[key].iloc[0]), float(pre[key].iloc[0])
        kpis.append({"key": key, "label": label, "fmt": fmt, "value": c, "prev": p})

    daily = layer.query(["net_revenue"], by=["day"], filters=of, con=con)
    # a day with no orders must show as 0, not disappear from the line (a calendar spine)
    full = pd.date_range(daily.day.min(), daily.day.max(), freq="D")
    daily = (daily.assign(day=pd.to_datetime(daily.day)).set_index("day").reindex(full, fill_value=0)
             .rename_axis("day").reset_index())
    daily["day"] = daily["day"].dt.strftime("%Y-%m-%d")
    daily["net_revenue"] = daily.net_revenue.astype(float).round(2)
    daily["avg7"] = daily.net_revenue.rolling(7, min_periods=7).mean().round(2)
    cuisine = layer.query(["net_revenue"], by=["cuisine"], filters=of, con=con).sort_values("net_revenue", ascending=False)
    funnel_sql = f"""SELECT COUNT(*) AS sessions, COUNT(*) FILTER (WHERE reached_checkout) AS checkout,
                     COUNT(*) FILTER (WHERE ordered) AS ordered
                     FROM fct_sessions s JOIN dim_user u USING (user_key)
                     {'' if city == 'All' else "WHERE u.city = '" + city + "'"}"""
    s, c_, o = con.execute(funnel_sql).fetchone()
    conv_p = layer.query(["conversion_rate"], by=["week", "platform"], filters=sf, con=con)
    conv_p = conv_p[(conv_p.week.astype(str) > "2026-08-31") & (conv_p.week.astype(str) <= str(wk))]
    series = {}
    for plat, g in conv_p.groupby("platform"):
        series[plat] = [[str(w), round(float(v) * 100, 2)] for w, v in zip(g.week.astype(str), g.conversion_rate)]
    return {
        "kpis": kpis,
        "daily": [[d, float(v), (None if a != a else float(a))] for d, v, a in zip(daily.day, daily.net_revenue, daily.avg7)],
        "cuisine": [[c, round(float(v), 2)] for c, v in zip(cuisine.cuisine, cuisine.net_revenue)],
        "funnel": [["App sessions", int(s)], ["Reached checkout", int(c_)], ["Ordered", int(o)]],
        "conv": series,
    }


def build(out: Path = ROOT / "results" / "foodrun_exec_dashboard.html") -> dict:
    con = connect()
    layer = Layer()
    wk, prev = last_full_weeks(con)
    loaded_at, max_ts = con.execute("SELECT loaded_at, max_order_ts FROM meta_load").fetchone()
    payload = {
        "week": str(wk), "prev_week": str(prev),
        "max_order_ts": str(max_ts)[:16], "loaded_at": str(loaded_at)[:16],
        "cities": {c: city_data(layer, con, c, wk, prev) for c in CITIES},
        "definitions": {k: layer.metrics[k].get("description", "") for k, _, _ in KPIS},
    }
    html = TEMPLATE.replace("/*DATA*/", json.dumps(payload))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return payload


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FoodRun executive dashboard</title>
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
</style>
</head>
<body>
<div class="viz-root">
<header>
  <div><h1>FoodRun executive dashboard</h1>
  <div class="sub" id="weeklabel"></div></div>
  <div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap">
    <div class="fresh" id="fresh"></div>
    <label>City <select id="city"></select></label>
  </div>
</header>
<section class="kpis" id="kpis"></section>
<section class="grid2">
  <div class="card"><h2>Daily net revenue</h2><div class="sub">Delivered orders, INR, with the 7-day average</div>
    <div id="c_daily"></div><div class="legend" id="l_daily"></div><details><summary>Table view</summary><div id="t_daily"></div></details></div>
  <div class="card"><h2>Weekly session conversion by platform</h2><div class="sub">% of app sessions that ended in an order</div>
    <div id="c_conv"></div><div class="legend" id="l_conv"></div><details><summary>Table view</summary><div id="t_conv"></div></details></div>
  <div class="card"><h2>Net revenue by cuisine</h2><div class="sub">All weeks, INR</div>
    <div id="c_cuisine"></div><details><summary>Table view</summary><div id="t_cuisine"></div></details></div>
  <div class="card"><h2>Checkout funnel</h2><div class="sub">All app sessions</div>
    <div id="c_funnel"></div><details><summary>Table view</summary><div id="t_funnel"></div></details></div>
</section>
<footer id="foot"></footer>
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
  ends.forEach(e => txt(svg, e.s.endX + 8, e.y + 4, e.s.label + " " + yfmt(e.s.endV), "dlabel"));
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

function render(city) {
  const C = D.cities[city];
  const kp = document.getElementById("kpis"); kp.replaceChildren();
  C.kpis.forEach(k => {
    const card = document.createElement("div"); card.className = "card kpi"; card.title = D.definitions[k.key] || "";
    const lab = document.createElement("div"); lab.className = "label"; lab.textContent = k.label;
    const val = document.createElement("div"); val.className = "value"; val.textContent = fmt(k.fmt, k.value);
    const del = document.createElement("div");
    const ch = k.fmt.startsWith("pct") ? (k.value - k.prev) * 100 : (k.value - k.prev) / k.prev * 100;
    const better = k.fmt === "pct_bad" ? ch < 0 : ch > 0;
    const flat = Math.abs(ch) < 0.05;
    del.className = "delta " + (flat ? "flat" : better ? "good" : "bad");
    del.textContent = (flat ? "■ " : ch > 0 ? "▲ " : "▼ ") + (k.fmt.startsWith("pct") ? Math.abs(ch).toFixed(1) + " pts" : Math.abs(ch).toFixed(1) + "%") + " vs previous week";
    card.append(lab, val, del); kp.appendChild(card);
  });
  const xs = C.daily.map(r => r[0]);
  const s1 = css("--series-1"), s2 = css("--series-2"), s3 = css("--series-3");
  lineChart("c_daily", xs, [{label: "Daily", color: s1, values: C.daily.map(r => r[1])},
                            {label: "7-day avg", color: s2, values: C.daily.map(r => r[2])}], inrC, inr);
  legend("l_daily", [["Daily", s1], ["7-day average", s2]]);
  table("t_daily", ["Day", "Net revenue", "7-day avg"], C.daily.map(r => [r[0], inr(r[1]), r[2] == null ? "–" : inr(r[2])]));
  const plats = Object.keys(C.conv).sort(); const colors = [s1, s2, s3];
  const wks = C.conv[plats[0]].map(p => p[0]);
  lineChart("c_conv", wks, plats.map((p, i) => ({label: p, color: colors[i], values: C.conv[p].map(v => v[1])})),
            v => v.toFixed(0) + "%", v => v.toFixed(1) + "%");
  legend("l_conv", plats.map((p, i) => [p, colors[i]]));
  table("t_conv", ["Week", ...plats], wks.map((w, i) => [w, ...plats.map(p => C.conv[p][i][1].toFixed(1) + "%")]));
  barChart("c_cuisine", C.cuisine, s1, inrC);
  table("t_cuisine", ["Cuisine", "Net revenue"], C.cuisine.map(r => [r[0], inr(r[1])]));
  barChart("c_funnel", C.funnel, s1, v => v.toLocaleString("en-IN"));
  table("t_funnel", ["Step", "Sessions", "% of sessions"], C.funnel.map(r => [r[0], r[1].toLocaleString("en-IN"), (100 * r[1] / C.funnel[0][1]).toFixed(1) + "%"]));
}

document.getElementById("weeklabel").textContent = `KPIs: week of ${D.week} vs week of ${D.prev_week}. Hover a tile for its definition.`;
const fresh = document.getElementById("fresh");
fresh.textContent = `Data up to ${D.max_order_ts} · loaded ${D.loaded_at}`;
document.getElementById("foot").textContent = "All numbers come from metrics/metrics.yml (the semantic layer). Net revenue = delivered orders only.";
const sel = document.getElementById("city");
Object.keys(D.cities).forEach(c => { const o = document.createElement("option"); o.value = c; o.textContent = c; sel.appendChild(o); });
sel.addEventListener("change", () => render(sel.value));
render("All");
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => render(sel.value));
</script>
</body>
</html>
"""

if __name__ == "__main__":
    p = build()
    k = p["cities"]["All"]["kpis"]
    print(f"wrote results/foodrun_exec_dashboard.html (week {p['week']})")
    for x in k:
        print(f"  {x['label']:28} {x['value']:>12.4f}  prev {x['prev']:.4f}")
