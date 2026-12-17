# 06: Converting API JSON into DataFrames (and Fetching in Parallel)

> The client from lesson 05 gives you Python dicts. This lesson turns them into DataFrames safely (explicit schema, raw copy kept), and shows when and how to spread API calls across Spark executors.

## What you'll learn
- Driver-side fetch → `createDataFrame` with an explicit schema
- Keeping the raw response in bronze
- Executor-side fetch with `mapPartitions`, and how to cap concurrency

**Lab:** [project/labs/lab_05_rest_api.py](project/labs/lab_05_rest_api.py) section 4 · pipeline code: `ingest_ratings` in [project/pipeline/foodrun_integrations.py](project/pipeline/foodrun_integrations.py)

---

## 1. Driver-side: the common case
```python
RATINGS_SCHEMA = "restaurant_id INT, rating DOUBLE, review_count INT, tags ARRAY<STRING>, updated_at STRING"
rows = [r for page in client.iter_ratings(updated_since=since) for r in page]
df = spark.createDataFrame([(r["restaurant_id"], float(r["rating"]), int(r["review_count"]), r["tags"], r["updated_at"])
                            for r in rows], RATINGS_SCHEMA)
```
- **Explicit schema, always.** Inference on dicts picks types from the sample (a rating of `4` becomes LONG, then `4.5` breaks it) and silently changes when the partner adds a field.
- Cast in Python (`float(...)`) or with `from_json` + schema (Ch 10) so a type surprise fails loudly at ingest, not three tables later.
- Keep timestamps as strings in bronze and parse them in silver with an explicit format (`to_timestamp(col, "yyyy-MM-dd'T'HH:mm:ss'Z'")`).
- For large responses, write pages to files (JSON Lines in a landing folder) as you go and read them with Spark, instead of holding everything in driver memory. That also gives you a replayable raw copy.

## 2. Keep the raw data
The pipeline appends every pull to **bronze** with metadata, before any MERGE:
```python
bronze = (df.withColumn("_ingested_at", F.current_timestamp())
            .withColumn("_run_id", F.lit(run_id))
            .withColumn("_source", F.lit("ratemyplate:/v1/ratings")))
bronze.write.format("delta").mode("append").save(".../bronze/ratings")
```
In the mini project bronze ends up with 3,730 rows for 2,550 restaurants: every version of every rating ever pulled, so you can rebuild silver, audit "what did the partner say on day 2", or debug a bad merge. Many teams store the **raw JSON string** too (`to_json(struct(*))` or the response body) so new fields aren't lost before the schema catches up (compare `_rescued_data` in Auto Loader, Ch 10).

## 3. Executor-side: many independent calls
```
== 4. Page-number pagination fetched by Spark executors in parallel (100 ms per call) ==
    1 partition(s): 25 pages -> 2500 rows in 2.74s (25 API calls)
    4 partition(s): 25 pages -> 2500 rows in 0.94s (25 API calls)
```
```python
def fetch_pages(page_numbers):            # runs on executors, once per partition
    cl = Client(BASE, TOKEN)               # one client (connection, token) per partition, not per row
    for p in page_numbers:
        for r in cl.get("/v1/ratings", {"page": p, "limit": 100})["data"]:
            yield (r["restaurant_id"], float(r["rating"]), int(r["review_count"]), r["tags"], r["updated_at"])

pages = spark.sparkContext.parallelize(range(1, total + 1), 4)      # 4 partitions = at most 4 concurrent callers
df = spark.createDataFrame(pages.mapPartitions(fetch_pages), schema)
```
- **Number of partitions = maximum concurrency.** Choose it from the API's rate limit, not from cluster size. 400 partitions against a 20 req/s API is a self-made DDoS.
- Each executor needs the client code (ship with `--py-files` or a wheel) and the token (broadcast it or read from the secret store on the executor).
- Retries happen **inside** the partition function. If a Spark task fails and is retried, it re-calls the API: fine for GETs, dangerous for POSTs (write side effects twice). Only use this pattern for idempotent reads.
- Common real uses: enrich 100k addresses via a geocoding API, call a per-id endpoint, fetch time slices (`updated_since` windows) of a big history in parallel.
- Results of executor-side fetches aren't cached: an action re-runs the calls. Write to bronze once, then work from there.

## 4. A pandas alternative
`df.mapInPandas(fn, schema)` or a pandas UDF batches rows into pandas DataFrames, handy when the API accepts batch requests (send 100 ids per call). Same rules about concurrency and idempotency.

## Try it
1. Change section 4 of the lab to 8 partitions and the mock to `rate=5`. What happens to time and to the number of 429s?
2. Write the API pages to `work/landing/ratings/page=N.json` as you fetch them, then read the folder with `spark.read.schema(...).json(...)`.
3. Add a `_raw` column with `F.to_json(F.struct("*"))` to bronze.

## Key takeaways
- Fetch on the driver for normal volumes; explicit schema; keep a raw bronze copy.
- Executor-side fetching via `mapPartitions` speeds up many independent calls; cap partitions to the API's limit.
- Only distribute idempotent calls; Spark retries tasks.

Next: [07: Incremental API loads](07-incremental-api-loads.md)
