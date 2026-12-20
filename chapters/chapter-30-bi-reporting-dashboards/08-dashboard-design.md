# 08: Dashboard Design That People Can Read

> A dashboard answers a few questions quickly for a specific audience. Everything on it should help that, and nothing should need explaining. The rules below are what separates a dashboard people use every Monday from one that gets opened once.

**Code:** [project/dashboard/build_dashboard.py](project/dashboard/build_dashboard.py) builds [results/foodrun_exec_dashboard.html](project/results/foodrun_exec_dashboard.html): one self-contained file with a freshness banner, a city filter, six KPI tiles, four charts with hover tooltips, a table view under each chart, and light/dark mode. Open it in a browser.

---

## 1. Start with the audience and the questions
| Audience | Questions | Page |
|---|---|---|
| Leadership | Are we growing? Is anything broken? | 4–8 KPI tiles, one trend, one breakdown |
| City managers | How is my city doing vs last week? Which restaurants are slipping? | Filtered by city (with RLS), restaurant table |
| Operations | What's late *right now*? | Near-live, alert-style |
| Analysts | Why did X change? | Exploration, drill-down |

Write the 3–5 questions at the top of your design doc. If a chart doesn't answer one of them, it doesn't go on the page.

## 2. Layout
- **Top-left is read first.** KPIs go there, then the main trend, then breakdowns.
- **Filters in one row at the top**, applying to the whole page.
- **A freshness banner:** "Data up to 14 Nov 22:04 · loaded 15 Dec 17:41". Users stop trusting a dashboard the first time they act on stale data without knowing it.
- **Consistent scales and units** across tiles (₹, %, counts).
- Explain definitions where people look: tile tooltips, plus a footer saying where the numbers come from.

## 3. Choosing the chart
| Job | Use | Avoid |
|---|---|---|
| One headline number | KPI tile with comparison | A gauge |
| Change over time | Line (columns for few periods) | Pie, area stacks with many series |
| Compare categories | Horizontal bars, sorted | 3D, pie with many slices |
| Part of whole, few parts | Stacked bar, or a pie with 2–3 slices | Donuts of 10 slices |
| Funnel steps | Bars in step order | Fancy funnel shapes that distort |
| Two measures of different scale | Two charts | **Dual y-axis** (the most misleading chart type) |
| Exact values | A table | A chart with a label on every point |

## 4. Colour and accessibility
- **Colour follows meaning:** one colour for a single series; a fixed order of distinct hues for categories; red/green only for good/bad status, always with ▲▼ or text too.
- **Bad can go up:** cancellation rate rising is shown red. The dashboard's KPI code knows which metrics are "lower is better".
- **Colour-blind safety:** the dashboard's three series colours were checked with a colour-vision-deficiency validator. Identity is never colour alone: lines are labelled at their ends and there's a legend.
- **Dark mode** uses its own tuned colours, not an inverted page.
- **Table view** under every chart, for screen readers, exact numbers and copying.
- Text never in the series colour; text uses text colours.

## 5. Interaction
- Hover tooltips with the exact value and date (the line charts use a crosshair that snaps to the nearest day).
- Filters that change every chart consistently (the city filter recomputes KPIs, revenue, cuisine, funnel and conversion).
- Drill-down from a KPI to the detail page.
- Don't hide important information behind a hover. Tooltips add detail; they shouldn't be the only place a number lives.

## 6. A review checklist before you publish
- [ ] Each chart answers one of the written questions
- [ ] Every KPI has a comparison and good/bad colouring
- [ ] Periods are complete (no half week vs full week)
- [ ] Freshness is visible
- [ ] Definitions are available on hover or in a footer
- [ ] No dual axes, no 3D, no pie with more than 3 slices
- [ ] Works filtered to the smallest segment (one city), including days with no data
- [ ] The numbers pass the tests in lesson 10

## Check yourself
1. Where does the eye go first, and what belongs there?
2. Why is a dual-axis chart misleading? What do you do instead?
3. Why is the cancellation-rate tile red when it goes up?

---

**Next:** [09: Dashboard Performance](09-dashboard-performance.md)
