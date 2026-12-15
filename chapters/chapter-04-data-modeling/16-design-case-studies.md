# 16: Design Case Studies (Interview Walkthroughs)

> Six whiteboard-style design questions with model answers. **Try each one yourself first** (15–20 minutes, on paper), then compare. There's rarely one correct answer: interviewers look for **clarifying questions, a declared grain, sensible dimensions, history handling and trade-offs**.

## The answer template (use it every time)
1. **Clarify** (2–3 minutes): processes, key questions, volumes, freshness, history needs, sources.
2. **Business processes** → one fact table each.
3. **Grain** of each fact (one sentence).
4. **Dimensions** (and which attributes need SCD2).
5. **Facts/measures** (additive? semi-additive?).
6. **Special patterns**: snapshots, bridges, role-playing, late data.
7. **Physical notes**: partitioning/clustering, volumes, incremental loads.
8. **Sample queries** that prove the model answers the questions.

---

## Case 1: Ride-hailing (Uber/Ola-style)

**Clarifying questions:** Do we need the trip lifecycle (requested → accepted → started → completed/cancelled)? Surge pricing? Driver ratings? Analysis by city and hour? How many trips per day (assume 5M)?

| Process | Fact table | Grain | Type |
|---|---|---|---|
| Trips | `fact_trip` | One row per **trip** | Accumulating snapshot (milestone timestamps) or transaction (completed trips) |
| Trip requests | `fact_trip_request` | One row per request (including unfulfilled ones) | Transaction |
| Driver activity | `fact_driver_daily` | One row per driver per day | Periodic snapshot (online hours, trips, earnings) |
| Payments | `fact_payment` | One row per payment transaction | Transaction |

```
dim_date ── dim_time_of_day (hour, peak flag)
   │
fact_trip ── dim_rider (SCD2: city, segment) · dim_driver (SCD2: vehicle, rating band, city)
   │        dim_location as PICKUP and DROPOFF (role-playing: zone, city) · dim_vehicle_type
   │        dim_payment_method · junk dim: trip_profile (surge Y/N, promo Y/N, cancelled_by)
   └─ measures: fare_amount, surge_multiplier (non-additive!), distance_km, duration_min, wait_time_min, tip_amount
      milestones: requested_at, accepted_at, started_at, completed_at
```
**Talking points:** pickup/drop-off are **role-playing** location dimensions; store `surge_amount` (additive) rather than only the multiplier; cancellations are a stage (and `cancelled_by` goes in a junk dimension); partition `fact_trip` by date and cluster by city; real-time ops dashboards come from a streaming aggregate, not from the warehouse fact.
**Sample question:** "Average wait time by city and hour last week" → `AVG(wait_time_min)` from `fact_trip` + `dim_location (pickup)` + `dim_time_of_day` + `dim_date`.

---

## Case 2: Retail bank

**Clarifying questions:** Accounts with balances? Card transactions? Loans? Regulatory reporting (point-in-time balances)? Joint accounts?

| Process | Fact table | Grain | Type |
|---|---|---|---|
| Transactions | `fact_account_txn` | One row per posted transaction | Transaction |
| Balances | `fact_account_balance_daily` | One row per account per day | **Periodic snapshot** (semi-additive balance) |
| Loan applications | `fact_loan_application` | One row per application | **Accumulating snapshot** (applied → approved → disbursed) |

Dimensions: `dim_account` (SCD2: product type, branch, status), `dim_customer` (SCD2: segment, risk band; a **mini-dimension** for fast-changing credit-score bands), `dim_branch`, `dim_txn_type`, `dim_channel`, `dim_date`, `dim_currency`.
**Joint accounts** → a **bridge** `bridge_account_customer` (with a weighting factor, or an `ownership_pct`).
**Talking points:** balances are **semi-additive** (sum across accounts, never across days; month-end = the last day's snapshot); transactions are insert-only (reversals are new rows); audit and lineage requirements may justify **Data Vault** in the integration layer; PII masking (Unity Catalog column masks); multi-currency amounts plus a reporting-currency conversion.

---

## Case 3: Music streaming (Spotify-style)

**Clarifying questions:** What counts as a "stream" (≥ 30 seconds)? Royalty reporting per artist/label? Recommendations? Subscription revenue?

| Process | Fact | Grain |
|---|---|---|
| Listening | `fact_stream` | One row per play event (billions/day → aggregate tables) |
| Subscriptions | `fact_subscription_daily` | One row per user per day (plan, status): periodic snapshot for MRR/churn |
| Royalties | `fact_royalty_monthly` | One row per track per rights-holder per month |

Dimensions: `dim_user` (SCD2: country, plan; age band in a mini-dimension), `dim_track` (album, genre, duration), `dim_artist`; a **bridge** `bridge_track_artist` for featured artists (with weighting for royalty splits); `dim_device`, `dim_date`, `dim_time`.
**Talking points:** a **bridge with weights** for multi-artist tracks (allocation must sum to 100%, or royalties get double-paid); `fact_stream` is huge, so cluster by date and user, and build `agg_stream_daily_track` for dashboards; "skips" and "≥ 30 s plays" are flags or measures on the event; sessionization for engagement (Chapter 1 pattern).

---

## Case 4: Ad-tech (impressions & clicks)

**Clarifying questions:** Impression and click volumes (assume 10B impressions/day)? Attribution window? Real-time budget pacing?

| Fact | Grain | Notes |
|---|---|---|
| `fact_impression` | One row per ad impression | Massive; keep it in the lake, partitioned by date/hour |
| `fact_click` | One row per click (with `impression_id`) | Joined to impressions for CTR |
| `fact_conversion` | One row per attributed conversion | The attribution logic is a business rule (last-click, linear…) |
| `agg_campaign_hourly` | Campaign × hour | **CTR = SUM(clicks) / SUM(impressions)**, never an average of CTRs |

Dimensions: `dim_campaign` → `dim_ad_group` → `dim_creative` (often flattened into one hierarchy), `dim_advertiser`, `dim_publisher`/`dim_placement`, `dim_device`, `dim_geo`, `dim_date`, `dim_hour`.
**Talking points:** ratios are **non-additive**: store the counts; late events (clicks arriving hours later) need watermarks and partition reprocessing; dedupe events by `event_id` (idempotent streaming); a **Kappa-style** streaming design for pacing, with batch reconciliation for billing.

---

## Case 5: HR / workforce analytics

**Clarifying questions:** Headcount over time? Attrition? Org-hierarchy rollups? Salary history (sensitive)?
| Fact | Grain | Type |
|---|---|---|
| `fact_headcount_monthly` | One row per employee per month-end | Periodic snapshot (headcount is semi-additive over time) |
| `fact_employee_event` | One row per HR event (hire, promotion, transfer, exit) | Transaction (factless or with a salary delta) |
| `fact_recruitment` | One row per candidate application | Accumulating snapshot (applied → interviewed → offered → joined) |

Dimensions: `dim_employee` (SCD2: department, grade, manager, location), `dim_department`, `dim_job`, `dim_date`; an **org hierarchy** via flattened levels plus a **closure bridge** for "everyone under manager X" (file 08).
**Talking points:** "headcount at month-end" comes from the snapshot, not a sum of hires; attrition rate = exits / average headcount (computed from additive parts); salary in a restricted fact or columns with masking; manager changes are SCD2 on the employee (or the bridge is rebuilt per snapshot date).

---

## Case 6: Inventory & supply chain

**Clarifying questions:** Stock levels per warehouse per day? Purchase orders? Stock movements? Days of supply?
| Fact | Grain | Type |
|---|---|---|
| `fact_inventory_daily` | Product × warehouse × day | **Periodic snapshot**: on-hand quantity and value (semi-additive) |
| `fact_stock_movement` | One row per movement (receipt, shipment, adjustment, transfer) | Transaction (signed quantities: + in, − out) |
| `fact_purchase_order_line` | One row per PO line | Accumulating snapshot (ordered → shipped → received → invoiced) |

Dimensions: `dim_product` (SCD2 on category and supplier), `dim_warehouse` (role-playing as FROM and TO for transfers), `dim_supplier`, `dim_movement_type`, `dim_date`.
**Talking points:** the snapshot can be **derived** from movements (running sum) but is stored for fast "stock on date X" queries; reconcile snapshot deltas with movements daily; a transfer is two movements (out of A, into B) or one row with role-playing warehouses; days of supply = on_hand / average daily demand (computed, non-additive).

---

## Self-assessment rubric (how interviewers grade)
| Area | Strong answer shows |
|---|---|
| Clarification | Asked about processes, questions, volume, freshness and history before drawing |
| Grain | Declared explicitly for every fact; atomic where possible |
| Facts | Correct type (transaction/snapshot/accumulating/factless); additivity understood |
| Dimensions | Conformed, surrogate keys, SCD types chosen per attribute, role-playing/junk where natural |
| Patterns | Bridges, hierarchies, late data, aggregates when needed |
| Physical | Partitioning/clustering, incremental loads, idempotency |
| Communication | Explained the trade-offs, and validated the model with sample queries |

**Next:** [17-exercises.md](17-exercises.md)
