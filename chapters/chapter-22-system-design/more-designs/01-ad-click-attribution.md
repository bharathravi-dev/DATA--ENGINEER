# More Designs 01: Ad-Click Attribution

> "Restaurants pay FoodRun per order that came from an ad. Design the attribution pipeline." Money moves on every number, so the hard parts are counting each order once, removing duplicate and fake clicks, and being able to explain any invoice line.

**Lab:** [../project/labs/more_01_ad_click_attribution.py](../project/labs/more_01_ad_click_attribution.py) · output [../project/results/more/more_01_ad_click_attribution.txt](../project/results/more/more_01_ad_click_attribution.txt)

---

## 1. Clarify
- Attribution model: last click within 7 days (default), or multi-touch? Who decides changes, and are past invoices restated?
- Volume: 400M impressions, 12M clicks, 1.5M orders a day; festival peaks ×5.
- Freshness: advertiser dashboard within 15 minutes; invoices daily, final after a 7-day window closes.
- Fraud: click farms, bots, accidental double taps. Refund/cancellation rules for attributed orders.

## 2. Estimate
12M clicks/day ≈ 140/s average, ~700/s peak; each event ~300 B → 3.6 GB/day clicks, 120 GB/day impressions. Attribution join: 1.5M orders × clicks in the user's 7-day window; partition by user and day.

## 3. Design
```
app/web SDK ─► collector ─► Kafka (impressions, clicks)        orders (CDC from order DB)
                              │                                     │
                     stream job: dedup click_id (state 1 h),        │
                     bot rules (rate per user/device/IP),           │
                     write clean_clicks (Delta, by day)             │
                              ▼                                     ▼
                     attribution job (every 15 min, and daily final): orders ⋈ clean_clicks
                     on user_id within 7 days, last click wins ─► attributed_orders (one row per order)
                              ▼
            advertiser dashboard (provisional) · daily invoice (final after window) · audit tables
```

## 4. Deep dives (lab)
```
Duplicate click events removed: 4799; bot clicks removed: 3000
Naive join (every click):       10655 attributions, revenue 7,238,587.45
Last-click, deduped, no bots:   5560 attributions, revenue 3,796,125.67
Naive over-attributes by 91%; every attributed order appears once: True
Linear multi-touch credit total: 3,796,125.67 (equals last-click total: True)
```
- **Join fan-out is the classic bug.** Joining orders to *all* prior clicks counts an order once per click: 91% inflated revenue. `QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY click_ts DESC) = 1` makes the grain one row per order. Test it: `count(*) = count(DISTINCT order_id)`.
- **Dedup by event id**, not by (user, ad, second): client retries resend the same `click_id`.
- **Bots:** rate rules per user/device/IP (more than 30 clicks an hour here), known bad IP lists, and later a model. Keep removed clicks in a table with the reason, for disputes.
- **Multi-touch** credit must sum to the order's value; a check like the lab's catches broken weights.
- **Late data:** orders can be attributed to clicks up to 7 days old, and clicks can arrive late from offline phones. Provisional numbers every 15 minutes; final numbers when the window closes; invoices only from final.

## 5. Failure, cost, security, monitoring
- Idempotent attribution per day (overwrite the day's partition or MERGE on `order_id`).
- Reconcile: attributed orders ≤ orders; attributed revenue ≤ revenue; daily totals vs finance.
- Privacy: user ids pseudonymised; consent flags respected (no tracking without consent); retention limits.
- Monitor: click-to-order ratio per ad (sudden jumps = fraud), dedup rate, bot rate, dashboard freshness.

## 6. Pivots the interviewer may throw
- *"Switch to data-driven attribution next quarter."* Keep raw touchpoints per order (all clean clicks), so any model can be recomputed; version the attribution model in every output row.
- *"An advertiser disputes an invoice."* Store `order_id → click_id → ad_id` with the rule version; replay one order end to end.
- *"Real-time bidding needs attribution signals within a second."* Separate online counters (Redis/Flink) for bidding from the auditable batch numbers for billing.

## Check yourself
1. Why does a plain join over-count, and what single test catches it?
2. Why are invoices built from final, not provisional, numbers?
3. Where do you store removed bot clicks, and why?
