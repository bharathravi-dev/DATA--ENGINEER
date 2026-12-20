# 11: Solutions

Checked solutions (✅) run in [project/solutions/solutions.py](project/solutions/solutions.py); output in [results/solutions.txt](project/results/solutions.txt).

## 1. Clarifying questions (menu changes)
Who consumes changes (app search index, analytics, partner billing)? How fresh (seconds for availability, daily for analytics)? Volume (menus × changes/day)? Need history (price at order time → SCD2)? Source (OLTP tables → CDC, or partner API → polling/webhooks)? Biggest design changers: freshness and history.

## 2. ✅ GPS pings
Peak: 300k × 0.6 / 4 s = **45,000 pings/s**. Per day: 300k × 0.35 × 14 h × 3,600 / 4 ≈ **1.32B pings/day**. Raw: × 120 B ≈ 159 GB/day; compressed (÷6) × 90 days ≈ **2.4 TB**. Peak ingress 45k × 120 B = 5.4 MB/s → 2 partitions at 5 MB/s; plan 12+ for growth and consumer parallelism.

## 3. 500 TB
500e12 × 8 / (Gbps × 1e9 × 0.7) / 86,400: 1 Gbps ≈ 66 days, 10 Gbps ≈ 6.6 days, 40 Gbps ≈ 1.7 days. At 1 Gbps use appliances; at 10 Gbps the network is fine if the link is dedicated; copy cold first, sync hot partitions until cutover.

## 4. Notifications
50M/day ≈ 580/s average, but the 19:00 burst ×10 ≈ 5,800/s; 25 GB/day raw. The design is driven by the peak (queue partitions, sender workers, provider rate limits), not by storage.

## 5. Hourly ingest
Each hourly run rewrites the event-date partitions touched in that hour: usually today's (and yesterday's around midnight). 24× more runs, each rewriting a whole day's partition: switch silver to MERGE (insert-only by event_id) or partition by event_hour to avoid rewriting 125 GB 24 times a day.

## 6. ✅ Hopping windows
Each event belongs to size/hop = 5 windows, starting at its minute and the four minutes before. Checked against brute force over 65 window starts.

## 7. Session windows
Keep per-user (last_event_time, session_start, count); close a session when the watermark passes last_event + 30 min. State = active users × small record; it grows with concurrent users and with the watermark.

## 8. Watermark choice
From lab 03, 60 s already gives 98.0%; 600 s gives ~98.9% (683 errors / 60,000), still short of 99% because 2% of events arrive up to 30 minutes late. Answer: 99% within 2 minutes isn't achievable with this lateness profile; agree the target with product (e.g. 98% within 2 minutes, exact next morning via batch restatement). Saying "the requirement conflicts with the data" is the senior answer.

## 9. ✅ Delete then re-create
Tombstones keep the delete's LSN; the re-create (higher LSN) updates the tombstone row back to live; an older delete arriving later loses the LSN comparison. Checked: final row `('again', 4, False)`.

## 10. SCD2 by timestamp
`valid_from = source commit ts`, `valid_to = lead(valid_from) over (partition by id order by ts, lsn)`; use LSN as the tie-breaker for changes in the same millisecond.

## 11. Delivery fee double counting
A 30-rupee fee on each of 3 order lines sums to 90. Keep fees in `fact_order` (order grain) or allocate (30/3 per line) and document it.

## 12. ✅ Point-in-time lookup
Half-open `[valid_from, valid_to)`: a change at exactly 03-10 00:00 belongs to the new version. Inclusive both ends would match two versions at the boundary.

## 13. Device sharing
State per device: set of cards in 24 h. Rule: ≥ 3 cards on one device → +40. A ring of 5 cards on 2 devices gets caught after the third card; precision improves because genuine devices rarely see 3 cards.

## 14. Label pipeline
Daily chargeback files → bronze → silver.chargebacks (payment_id, reason, date); `labels = decisions LEFT JOIN chargebacks` after the 8-week maturity window; training rows use the features stored at decision time (logged with each decision) or point-in-time lookups; rows younger than the window are excluded or labelled "unknown".

## 15. Rounding bug
Rounding to 1 decimal changes values but keeps counts; sums differ slightly, so level 2 catches it (and level 3 too).

## 16. ✅ Drill-down
Hash rows into 32 buckets by `id % 32` on both sides, compare `bit_xor(hash(...))` per bucket, then compare rows only in mismatched buckets: buckets [0, 17] → rows [17, 512]. Repeat with more buckets for big partitions.

## 17. Cutover runbook (outline)
Preconditions: reconciliation green 10 days; owner sign-off; rollback tested. Steps: freeze dashboard changes, repoint the dataset to the new table, refresh, compare 5 key numbers with the old, announce. Rollback: repoint to the old table (kept read-only for 30 days).

## 18–22
Use [09-mini-project-foodrun-platform-design.md](09-mini-project-foodrun-platform-design.md)'s rubric. For 20: Kafka partitions and stream cluster ×10, ops path moves to a real-time OLAP store or Flink for 5 s freshness, more aggressive compaction/clustering, and a cost line per order to watch. For 21: surge needs per-area supply/demand every 30 s: geohash keys, sliding windows in a stream processor, an online store read by the pricing service, and an offline replay to evaluate pricing changes.

---

**Next:** [12: Interview Questions](12-interview-questions.md)
