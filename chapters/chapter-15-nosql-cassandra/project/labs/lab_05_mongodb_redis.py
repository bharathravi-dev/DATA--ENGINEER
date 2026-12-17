"""Lab 05: MongoDB and Redis basics on FoodRun data, using in-process emulators (mongomock, fakeredis), so no servers
are needed. The API calls are the same as pymongo / redis-py against real servers: swap the client line to use one.
"""
import json
import time

import fakeredis
import mongomock

print("=" * 70)
print("MongoDB: documents (one restaurant with its menu embedded)")
print("=" * 70)
client = mongomock.MongoClient()          # real server: pymongo.MongoClient("mongodb://localhost:27017")
db = client.foodrun
db.restaurants.insert_many([
    {"_id": 1, "name": "Dosa Corner", "city": "Pune", "rating": 4.5, "tags": ["south-indian", "veg"],
     "menu": [{"item": "Masala Dosa", "price": 120}, {"item": "Filter Coffee", "price": 40}]},
    {"_id": 2, "name": "Biryani House", "city": "Chennai", "rating": 4.4, "tags": ["biryani"],
     "menu": [{"item": "Chicken Biryani", "price": 280}], "delivery": {"radius_km": 6, "free_above": 499}},
    {"_id": 3, "name": "Pizza Planet", "city": "Pune", "rating": 3.9, "tags": ["pizza", "veg"],
     "menu": [{"item": "Margherita", "price": 250}, {"item": "Farmhouse", "price": 380}]},
])
print("documents can differ: only restaurant 2 has a 'delivery' sub-document")
print("\nfind Pune restaurants with rating >= 4, only name and rating:")
for d in db.restaurants.find({"city": "Pune", "rating": {"$gte": 4}}, {"_id": 0, "name": 1, "rating": 1}):
    print("   ", d)
print("\nfind restaurants having any menu item under 100 (query inside an embedded array):")
print("   ", [d["name"] for d in db.restaurants.find({"menu.price": {"$lt": 100}})])
print("\nfind by tag (array contains):", [d["name"] for d in db.restaurants.find({"tags": "veg"})])

db.restaurants.update_one({"_id": 3}, {"$set": {"rating": 4.1}, "$push": {"menu": {"item": "Garlic Bread", "price": 99}}})
print("\nupdate_one with $set + $push ->", db.restaurants.find_one({"_id": 3}, {"_id": 0, "rating": 1, "menu.item": 1}))

print("\naggregation pipeline: average menu price per city")
pipeline = [{"$unwind": "$menu"},
            {"$group": {"_id": "$city", "avg_price": {"$avg": "$menu.price"}, "items": {"$sum": 1}}},
            {"$sort": {"_id": 1}}]
for d in db.restaurants.aggregate(pipeline):
    print(f"    {d['_id']:8s} avg {d['avg_price']:.1f} over {d['items']} items")
db.restaurants.create_index([("city", 1), ("rating", -1)])
print("\nindexes:", sorted(db.restaurants.index_information().keys()))
print("same as SQL: WHERE city=? ORDER BY rating DESC uses the compound index (city asc, rating desc)")

print()
print("=" * 70)
print("Redis: in-memory key-value with data structures")
print("=" * 70)
r = fakeredis.FakeRedis(decode_responses=True)   # real server: redis.Redis(host="localhost", port=6379, decode_responses=True)

# 1. cache-aside with TTL
calls = {"n": 0}


def slow_menu_from_db(rid):
    calls["n"] += 1
    time.sleep(0.05)
    return {"restaurant_id": rid, "items": ["Masala Dosa", "Filter Coffee"]}


def get_menu(rid):
    key = f"menu:{rid}"
    cached = r.get(key)
    if cached:
        return json.loads(cached), "hit"
    val = slow_menu_from_db(rid)
    r.set(key, json.dumps(val), ex=300)       # expire after 5 minutes
    return val, "miss"


print("1. cache-aside:", [get_menu(1)[1] for _ in range(3)], f"-> database called {calls['n']} time, TTL {r.ttl('menu:1')} s")

# 2. counters
for _ in range(5):
    r.incr("orders:today:Pune")
r.incrby("orders:today:Chennai", 3)
print("2. atomic counters:", {k: r.get(k) for k in sorted(r.keys("orders:today:*"))})

# 3. sorted set leaderboard
for name, score in [("Dosa Corner", 4.5), ("Biryani House", 4.4), ("Pizza Planet", 4.1), ("Momo Point", 4.7)]:
    r.zadd("top_restaurants:Pune", {name: score})
print("3. sorted set top 3:", r.zrevrange("top_restaurants:Pune", 0, 2, withscores=True))

# 4. hash for a rider's live state
r.hset("rider:42", mapping={"lat": "18.52", "lon": "73.85", "status": "delivering", "order": "9001"})
r.expire("rider:42", 60)
print("4. hash:", r.hgetall("rider:42"), "| expires in", r.ttl("rider:42"), "s")

# 5. rate limiting: fixed window counter
def allowed(user, limit=3):
    k = f"rl:{user}:{int(time.time() // 60)}"
    n = r.incr(k)
    r.expire(k, 60)
    return n <= limit


print("5. rate limit (3/min):", [allowed("u1") for _ in range(5)])

# 6. a list as a simple queue, and a stream
r.rpush("queue:emails", "order 9001 confirmed", "order 9002 confirmed")
print("6. list as queue: LPOP ->", r.lpop("queue:emails"), "| remaining", r.llen("queue:emails"))
r.xadd("events:orders", {"order_id": "9001", "status": "PLACED"})
r.xadd("events:orders", {"order_id": "9001", "status": "DELIVERED"})
print("   stream (XADD/XRANGE):", [fields for _id, fields in r.xrange("events:orders")])
print("\nRedis keeps everything in RAM: great for caches, counters, sessions, rate limits, leaderboards;")
print("not your system of record unless persistence (RDB/AOF) and replication are configured.")
