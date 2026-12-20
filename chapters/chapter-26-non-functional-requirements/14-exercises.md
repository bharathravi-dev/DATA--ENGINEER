# 14 · Exercises

✅ = solution checked by code in [solutions/solutions.py](project/solutions/solutions.py). Others: compare with [15-solutions.md](15-solutions.md).

## Scale and capacity (lessons 01–03)
1. ✅ The app team proposes sending half the fields in click events (175 bytes instead of 350). How much lake storage does it save at 10M orders a day over 3 years?
2. ✅ How many Kafka partitions are needed at 10M orders a day if one consumer handles 4,000 events/s?
3. The city-ops trigger moves from 30 s to 10 s and the dashboard cache to 15 s. Recompute the freshness budget. What else would you check before agreeing?
4. FoodRun reaches 100M orders a day. Using lab 02's numbers, would you partition the orders table by date + hour? What about the clicks table, which is about 30× larger?

## Reliability (lessons 04–07)
5. ✅ For a 99.9% freshness SLO over 30 days: what is the error budget in minutes, and what burn rate empties it in 2 days?
6. Finance wants an SLA of "payouts table ready by 06:00, 99.9% of days". Explain what that means in late days per year, and propose an SLO and SLA pair.
7. ✅ Make a daily Gold write idempotent with a partition overwrite, and prove that 3 runs give the same table.
8. Design exactly-once from Kafka to a Delta table without Spark. What must be in the same commit, and what happens on a crash between writing and committing the Kafka offset?
9. ✅ The tier-2 DR copy is 6 TB and the RTO is 4 hours. With 75 minutes of fixed detect, decide and validate time, what restore throughput do you need?
10. Kafka retention is 7 days and the async replication lag is up to 5 minutes. A region fails at 19:00 and nobody notices until 21:30. What is the real RPO, and is anything permanently lost?
11. ✅ With 5 attempts, base 0.2 s, cap 10 s and full jitter, what is the maximum total backoff per message?

## Security (lessons 08–10)
12. Design the roles for FoodRun's support team (four cities, one team lead) and the fraud team. Which columns are masked, which rows filtered, and what is logged?
13. ✅ Write a bucket policy for `foodrun-exports` that passes the linter.
14. ✅ Rewrite the JDBC connection from lab 08 so the secret scan finds nothing.
15. A customer asks for erasure. Their data is in the lake, two replicas, and 90 days of backups. Compare rewriting the data with crypto-shredding. What must be true for crypto-shredding to work?

## Cost (lessons 11–12)
16. ✅ Recompute month-2 cost per 1,000 orders without the city-ops trigger mistake. Does it meet the 1.10 target?
17. ✅ If serverless cost 3× the provisioned hourly price, at how many busy hours a day would it break even?
18. The nightly payouts job (2 hours, SLO 06:00) is a candidate for spot instances. Write the conditions under which you'd allow it.
19. Write a cluster policy for analysts' ad-hoc clusters. Which limits would you set, and how would someone get an exception?

## Synthesis
20. Write the NFR section of a design doc for a new "rider earnings" dashboard (riders see today's earnings in the app). Cover scale, freshness, reliability, DR tier, classification and cost, with numbers.

---

**Next:** [15 · Solutions](15-solutions.md)
