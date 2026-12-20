# Redis Commands

> **What it is:** an **in-memory key-value store**. It's extremely fast (sub-millisecond), because all the data lives in RAM, with optional persistence to disk. Values can be strings, hashes, lists, sets, sorted sets, streams and more.
> **Typical uses:** caching, sessions, rate limiting, leaderboards, real-time counters, pub/sub, queues, and feature serving for ML.
> **As a data engineer:** you may write aggregated results to Redis for **low-latency serving** (e.g. a Spark streaming job updates the "orders in the last 5 minutes" counters that an app reads), or use it as a cache in front of a warehouse.
> **Managed:** Amazon ElastiCache / MemoryDB, Azure Cache for Redis, Google Memorystore, Redis Cloud. **Valkey** is an open-source fork with the same commands.

---

## 1. Connecting
```bash
redis-cli                          # localhost:6379
redis-cli -h host -p 6379 -a "$REDIS_PASSWORD"    # read the password from an env var
redis-cli --tls -h host -p 6380    # TLS (managed services)
redis-cli PING                     # → PONG
```
| Command | Does |
|---|---|
| `SELECT 1` | Switch to logical database 1 (0–15; default 0) |
| `DBSIZE` | Number of keys |
| `INFO` / `INFO memory` | Server stats |
| `KEYS user:*` | ⚠️ Find keys by pattern. **Blocks the server**, so never run it in production |
| `SCAN 0 MATCH user:* COUNT 100` | ✅ Iterate keys safely (cursor-based) |
| `TYPE key` | The value type |
| `EXISTS key` / `DEL key` / `UNLINK key` | Check / delete (UNLINK deletes asynchronously) |
| `RENAME old new` | Rename a key |
| `FLUSHDB` / `FLUSHALL` | ⚠️ Delete everything in this database / every database |

**Key naming convention:** `object:id:field`, e.g. `customer:1`, `orders:2026-03-01:count`, `session:abc123`.

---

## 2. Strings (the simplest type: one key → one value)
```bash
SET customer:1:name "Anil"
GET customer:1:name                 # "Anil"
SET page:home:html "<html>…" EX 60  # expires in 60 seconds (cache)
SET lock:job42 "worker-1" NX EX 30  # set only if it does NOT exist → a simple distributed lock
MSET a 1 b 2                        # set several keys
MGET a b
INCR orders:today:count             # atomic counter → 1, 2, 3…
INCRBY revenue:today 60800
DECR stock:laptop
APPEND log:1 "more text"
STRLEN customer:1:name
```

## 3. Expiry (TTL)
```bash
EXPIRE session:abc123 1800          # expire in 30 minutes
TTL session:abc123                  # seconds left (-1 = no expiry, -2 = key doesn't exist)
PERSIST session:abc123              # remove the expiry
SETEX otp:98xxxx 300 "482913"       # set + expiry in one command
```

## 4. Hashes (like a row/object: key → field → value)
```bash
HSET customer:1 name "Anil" city "Bangalore" signup "2025-11-01"
HGET customer:1 city                # "Bangalore"
HGETALL customer:1                  # all fields and values
HMGET customer:1 name city
HINCRBY customer:1 order_count 1
HDEL customer:1 signup
HEXISTS customer:1 city
HKEYS customer:1 / HVALS customer:1 / HLEN customer:1
```

## 5. Lists (ordered; push/pop at both ends → queues and recent-item lists)
```bash
LPUSH recent:customer:1 "order:7" "order:3" "order:1"   # push to the head
RPUSH queue:emails "msg1" "msg2"                         # push to the tail
LRANGE recent:customer:1 0 -1                            # all elements (0 = first, -1 = last)
LPOP queue:emails / RPOP queue:emails
BRPOP queue:emails 5                                     # blocking pop (waits up to 5 s): a simple worker queue
LTRIM recent:customer:1 0 9                              # keep only the 10 most recent
LLEN queue:emails
```

## 6. Sets (unordered, unique members)
```bash
SADD customer:1:tags "premium" "vip"
SMEMBERS customer:1:tags
SISMEMBER customer:1:tags "vip"          # 1/0
SCARD customer:1:tags                    # count
SADD visitors:2026-03-01 "u1" "u2" "u3"
SADD visitors:2026-03-02 "u2" "u3" "u4"
SINTER visitors:2026-03-01 visitors:2026-03-02    # visited both days → u2, u3
SUNION …  /  SDIFF …                              # union / difference
```

## 7. Sorted sets (unique members with a score → leaderboards, rankings, time-ordered data)
```bash
ZADD leaderboard:revenue 79800 "Anil" 60800 "Deepa" 19800 "Bhavna" 12800 "Chetan"
ZRANGE leaderboard:revenue 0 2 REV WITHSCORES        # top 3: Anil, Deepa, Bhavna   (older versions: ZREVRANGE)
ZSCORE leaderboard:revenue "Deepa"                   # 60800
ZREVRANK leaderboard:revenue "Anil"                  # 0 = first place (rank from the highest score)
ZINCRBY leaderboard:revenue 7000 "Chetan"
ZRANGE leaderboard:revenue 15000 70000 BYSCORE       # members with scores in a range
ZCARD leaderboard:revenue
ZREMRANGEBYSCORE events:ts 0 1767225600              # delete old entries (score = epoch timestamp)
```

## 8. Other data structures
| Type | Commands | Use |
|---|---|---|
| **Streams** (log, like a mini-Kafka) | `XADD orders * id 9 amount 800`, `XRANGE orders - +`, `XREADGROUP GROUP g c COUNT 10 STREAMS orders >`, `XACK` | Event streams with consumer groups |
| **Pub/Sub** | `SUBSCRIBE alerts`, `PUBLISH alerts "disk full"` | Fire-and-forget messaging (not stored) |
| **HyperLogLog** | `PFADD uv:2026-03-01 u1 u2`, `PFCOUNT uv:2026-03-01` | Approximate distinct counts using tiny memory |
| **Bitmaps** | `SETBIT active:2026-03-01 42 1`, `BITCOUNT active:2026-03-01` | Daily active users by user id |
| **Geo** | `GEOADD stores 77.59 12.97 "blr"`, `GEOSEARCH stores FROMLONLAT 77.6 12.9 BYRADIUS 10 km` | Nearby search |
| JSON (Redis Stack / Redis 8) | `JSON.SET`, `JSON.GET` | Store and query JSON documents |

## 9. Transactions & scripting
```bash
MULTI                     # queue commands
DECR stock:laptop
LPUSH orders:pending "order:9"
EXEC                      # run them all atomically (DISCARD to cancel)
WATCH stock:laptop        # optimistic locking: EXEC fails if the key changed after WATCH
EVAL "return redis.call('INCR', KEYS[1])" 1 counter:x    # Lua script (atomic)
```

## 10. Persistence & memory
| Setting | Meaning |
|---|---|
| RDB snapshots | A point-in-time dump every N seconds (`SAVE` / `BGSAVE`) |
| AOF (append-only file) | Logs every write; more durable |
| `maxmemory` + `maxmemory-policy` | What to evict when memory is full: `allkeys-lru` (typical for caches), `volatile-ttl`, `noeviction` |
| Replication / Cluster | Replicas for reads and failover; Redis Cluster shards keys over 16,384 hash slots |

## 11. Common patterns
```text
Cache-aside:   app reads Redis → miss → read the database → SET key value EX 300 → return
Rate limit:    INCR rate:user42:2026-03-01T10:05 ; EXPIRE … 60 ; reject if the value > 100
Session store: HSET session:<id> user 42 role admin ; EXPIRE session:<id> 1800
Leaderboard:   ZINCRBY board <points> <user> ; ZRANGE board 0 9 REV WITHSCORES
Dedup:         SET seen:<event_id> 1 NX EX 86400 → returns nil if already processed (idempotent consumer)
```

## Interview questions
1. Why is Redis fast? *(In-memory, simple data structures, a single-threaded event loop with no lock contention, efficient I/O.)*
2. Which data structure would you use for a leaderboard? A queue? Unique visitors?
3. How do you avoid losing data if Redis restarts?
4. What happens when memory is full?
5. Why shouldn't you use `KEYS *` in production?
6. Cache invalidation strategies: TTL, write-through, cache-aside.

## Gotchas
- RAM is expensive, so don't use Redis as your main database for large data
- Without persistence configured, a restart loses everything
- `KEYS`, `FLUSHALL` and big `SMEMBERS`/`HGETALL` calls on huge keys block the server
- Set TTLs on cache keys, or memory fills up
- Pub/Sub messages are lost if no one is subscribed (use Streams for durability)
