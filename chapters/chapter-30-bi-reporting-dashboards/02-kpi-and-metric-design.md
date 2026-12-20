# 02: KPI and Metric Design

> Most "the dashboard is wrong" tickets are really "two people meant different things by *revenue*". A metric needs a written definition, an owner and one implementation. This lesson is about writing that definition.

---

## 1. From goal to KPI
| Level | FoodRun example |
|---|---|
| Business goal | Grow profitable orders in our 4 cities |
| North-star metric | Weekly delivered orders |
| KPIs (watched weekly) | Net revenue, orders, AOV, cancellation rate, late delivery rate, session conversion |
| Diagnostic metrics | Funnel step conversion, delivery time p90, orders per active customer |
| Guardrails | Customer complaints, refund rate, rider wait time |

A dashboard for executives shows the KPIs. Diagnostics go one click deeper, on a separate page.

## 2. A metric definition has eight parts
| Part | Net revenue (FoodRun) |
|---|---|
| **Name** | `net_revenue` |
| **Business definition** | Money FoodRun keeps from orders |
| **Formula** | `SUM(amount)` |
| **Filters** | `status = 'delivered'` (cancelled and refunded excluded) |
| **Grain / time** | Order placed time, IST calendar day |
| **Dimensions allowed** | day, week, month, city, cuisine |
| **Owner** | Finance (definition), data team (implementation) |
| **Caveats** | Excludes delivery fees and taxes; refunds after 30 days are not reversed |

The `metrics.yml` file in [project/metrics/](project/metrics/metrics.yml) holds the formula, filters and description for each FoodRun metric. Lesson 04 turns it into SQL.

## 3. Types of metrics
| Type | Example | The rule |
|---|---|---|
| **Additive** | Revenue, orders | Can be summed across any dimension |
| **Semi-additive** | Account balance, inventory, active riders now | Sum across cities, but **not across time** (take the last or average) |
| **Non-additive: ratios** | AOV, conversion, cancellation rate | Compute from summed parts: `SUM(num) / SUM(den)`. **Never average the ratios** |
| **Non-additive: distinct counts** | Active customers | Re-count at each level; can't sum days into weeks |
| **Percentiles** | Delivery time p90 | Compute from raw rows or sketches; can't combine p90s |

The ratio rule is the classic bug. FoodRun's AOV across all cities is 518.09. The average of the four city AOVs is a different number. [tests/test_semantic.py](project/tests/test_semantic.py) proves it.

## 4. Good KPI tile design
- **Value + comparison + direction meaning:** "₹1,33,796 ▲ 16.3% vs previous week". A number with no comparison can't be judged.
- **Colour by good/bad, not by up/down:** a rise in cancellation rate is bad, so it's red even though it went up. The dashboard does this (`pct_bad` metrics).
- **Rates change in points:** 5.4% → 6.7% is "+1.3 pts", not "+24%".
- **Complete periods:** compare full weeks. A half week compared with a full week always looks like a drop. The dashboard picks the last *complete* week.
- **The definition is one hover away** (a tooltip on each tile).

## 5. Metric anti-patterns
| Anti-pattern | Fix |
|---|---|
| The same metric computed in 5 dashboards with 5 SQLs | One definition in the semantic layer |
| "Revenue" without saying gross or net | Name it `gross_order_value` vs `net_revenue` |
| Changing a definition silently | Version it, announce it, backfill history, add a note on the dashboard |
| Vanity metrics (total downloads ever) | Metrics that can go down and drive decisions |
| 40 KPIs on one page | 4–8 KPIs; everything else is diagnostic |

## Check yourself
1. Write the eight-part definition for "cancellation rate".
2. Why can't you average city AOVs to get the overall AOV?
3. Which metric types can't be summed across days?

---

**Next:** [03: Modeling for BI: Star Schemas, Date Dimensions and Rollups](03-modeling-for-bi.md)
