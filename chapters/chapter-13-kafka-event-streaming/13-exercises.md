# 13: Exercises

> Most exercises run against the local cluster (`./kafka/start_cluster.sh`). Solutions in [14-solutions.md](14-solutions.md). Difficulty: 🟢 easy · 🟡 medium · 🔴 hard.

## A. Fundamentals (lessons 01–03)
1. 🟢 A topic has 12 partitions. A consumer group has 15 members. How many are active? What about two groups of 6?
2. 🟢 Explain the difference between the log end offset, the high watermark and the committed offset.
3. 🟡 With the console producer, send 5 messages with key `r9` and 5 without a key to a 3-partition topic, then show which partitions they're in with the console consumer (`print.partition=true`).
4. 🟡 A consumer's processing takes 8 minutes per poll batch. What will happen to the group, and give two fixes.
5. 🟡 Your consumer lag graph shows a sawtooth that returns to zero every hour, and another consumer's lag climbs steadily. Interpret both.

## B. Replication and storage (lessons 04–05)
6. 🟢 RF=3, `min.insync.replicas=2`, `acks=all`. How many brokers can fail before (a) writes stop, (b) data is lost?
7. 🟡 Re-run lab 04 with `min.insync.replicas=3`. What happens when one broker stops? Why is this a common misconfiguration?
8. 🟡 Why is `unclean.leader.election.enable=false` the default? When might a team turn it on?
9. 🟡 A consumer was offline for 9 days on a topic with 7-day retention. What does it see when it restarts with `auto.offset.reset=earliest`? With `latest`?
10. 🔴 Design the topic config for "current restaurant status" that new services can bootstrap from without a database.

## C. Semantics and ordering (lessons 06–07)
11. 🟢 Classify: (a) auto-commit every 5 s, crash 3 s after a commit; (b) commit before processing; (c) commit after writing to the DB.
12. 🟡 In lab 06 section 1, change at-least-once to commit after every message. Predict and then measure duplicates.
13. 🟡 Why doesn't Kafka's exactly-once cover a consumer that writes to Postgres? Give two designs that achieve exactly-once results anyway.
14. 🟡 A Java producer and a Python producer both write `order-17` events to the same topic, but consumers see them out of order. Diagnose.
15. 🔴 You must increase a keyed topic from 12 to 24 partitions without breaking per-key ordering for consumers. Describe a migration.

## D. Schemas and Connect (lessons 08–09)
16. 🟢 Under BACKWARD compatibility, which are allowed: add optional field with default; add required field; delete a field; rename a field; change `int` to `long`?
17. 🟡 Extend lab 08's `TinyRegistry` with a FORWARD mode and test deleting `coupon_code`.
18. 🟡 In lab 09, kill the Connect worker, append 2 lines, restart it. Prove the sink receives only the new lines.

## E. KRaft and managed services (lessons 10–11)
19. 🟢 Why do production clusters use 3 or 5 controllers, never 2 or 4?
20. 🟡 Map the mini project to Amazon Kinesis: what replaces partitions, consumer groups, committed offsets and the DLQ?

## F. Mini project (lesson 12)
21. 🟡 Do "make it yours" #1: switch to Kafka-committed offsets and create a crash window between the DB commit and the Kafka commit. Report what the `seq` check catches.
22. 🔴 Add per-partition lag monitoring to `run_demo` and print it every 2 seconds.

---

**Next:** [14: Solutions](14-solutions.md)
