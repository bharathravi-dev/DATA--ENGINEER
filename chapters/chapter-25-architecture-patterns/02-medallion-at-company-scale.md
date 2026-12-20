# 02 · Medallion at Company Scale ⭐⭐

> Lab: [lab_02_medallion_ownership_slas.py](project/labs/lab_02_medallion_ownership_slas.py) · output: [results](project/results/labs/lab_02_medallion_ownership_slas.txt)

Ch 7 lesson 13 taught Bronze → Silver → Gold as a technique. In a company with 30 teams, the hard questions are about people: **who owns each layer, what does each layer promise, and who gets woken up when it breaks?**

## 1. What each layer promises

| Layer | Contents | Promise (contract) | Typical owner | Typical freshness SLA |
|---|---|---|---|---|
| **Bronze** | Raw, as received, append-only, plus load metadata | "Everything the source sent, nothing lost, replayable" | Ingestion / platform team | Minutes after arrival |
| **Silver** | Deduplicated, typed, conformed, quarantined bad rows | "Each row is valid and appears once; rejects are explained" | Source-aligned domain team | About 1 hour after day close |
| **Gold** | Business aggregates, dimensional models, features | "Matches the agreed metric definition (lesson 09)" | Analytics engineering / consuming domain | Before business hours |

Two rules make this work at scale:
1. **Every layer reconciles with the one below it.** Lab 02 accounts for every Bronze row:

   ```
   bronze rows                   40,824
   - exact duplicates removed     1,142
   - rejected: missing_city          25
   - rejected: negative_amount       40
   = silver rows                 39,617
   ```
   Losing a row without a reason fails the run. Ch 23 lesson 13's "the numbers don't match" incidents start when nobody owns this check.
2. **Rejects are data, not logs.** They go to a quarantine table that has an owner and a review process (Ch 20 lesson 04).

## 2. The layer registry: owners, SLAs, consumers

Lab 02 keeps a small registry. In real life it lives in the catalog (Unity Catalog tags, a DataHub ownership aspect, or a YAML file in Git):

```python
"silver.orders": dict(owner="orders-domain", sla_minutes_after_close=90,
                      upstream=["bronze.orders"], consumers=["gold.city_daily", "gold.restaurant_payouts"])
```

From last night's run log, it builds the SLA report:

```
table                    owner                   due   done  status
bronze.orders            ingestion-platform   00:30  00:22  ok
silver.orders            orders-domain        01:30  02:21  BREACHED by 51 min
gold.city_daily          analytics-eng        03:00     --  BREACHED (not done)
gold.restaurant_payouts  finance-data         04:00     --  at risk: upstream late
```

**Who to page:**
- Page the owner of the **first** breach (silver). Gold owners get a heads-up, not a page, because they can't fix silver.
- The impact list (CEO dashboard, payouts job) tells you how urgent the breach is. A late payouts job means restaurants are paid late, which is worse than a late chart.

## 3. Layer SLAs must add up

Gold can't promise 03:00 if Silver promises 01:30 and Gold takes 2 hours to build. Work backwards from the consumer:

```
CEO dashboard needed 08:00  →  gold due 07:00 (1 h buffer)  →  gold build 45 min  →  silver due 06:15
→ silver build 40 min → bronze due 05:35.  The real bronze SLA (00:30) leaves 5 hours of slack: good.
```

Ch 26 lesson 02 turns these promises into SLOs with error budgets.

## 4. Variations you'll meet

- **More layers:** "landing / raw / bronze / silver / gold / platinum". The names matter less than the promises. Ask what each layer promises.
- **Domain-owned Silver and Gold (mesh, lesson 03):** each domain runs its own medallion and publishes Gold as a data product.
- **Skipping Silver for streams:** event streams that are already clean (schema registry, Ch 13 lesson 08) can go Bronze → Gold, but keep Bronze for replay.
- **Gold is not always aggregated:** a clean, wide, consumer-shaped table (a "one big table") is Gold too.

## Interview angle
"How do you run medallion across many teams?" Give each layer a promise, an owner and an SLA. Reconcile each layer against the one below it. Keep a lineage-aware registry so a breach pages the right owner and shows the downstream impact. Work SLAs backwards from the consumer's deadline.

---

**Next:** [03 · Data Mesh, Data Fabric and Team Models](03-data-mesh-fabric-team-models.md)
