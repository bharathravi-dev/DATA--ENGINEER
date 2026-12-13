#!/usr/bin/env bash
# Run the whole FoodRun MapReduce mini project on your laptop. No Hadoop needed.
#
#   ./run_local.sh            # 100,000 generated orders
#   ./run_local.sh 1000000    # 1 million orders (du -sh shows about 72M)
#
# The "cat | mapper | sort | reducer" pipeline is exactly what Hadoop Streaming
# runs on a cluster: Hadoop just does the cat, the sort and the moving of data
# across many machines for you.
set -euo pipefail
cd "$(dirname "$0")"

ORDERS="${1:-100000}"
OUT=data/generated
RESULTS=results
mkdir -p "$RESULTS"

echo "== Step 1: check the scripts on the 12-order sample =="
cat data/orders_sample.csv | python3 mapreduce/mapper_city_count.py | sort | python3 mapreduce/reducer_sum.py
echo "(expected: Bangalore 5, Chennai 2, Hyderabad 2, Mumbai 3)"
echo

echo "== Step 2: generate $ORDERS orders, one folder per day =="
rm -rf "$OUT"
python3 generate_orders.py --orders "$ORDERS" --out "$OUT"
du -sh "$OUT"
echo

echo "== Step 3: orders per city (Streaming style: cat | map | sort | reduce) =="
time (cat "$OUT"/*/orders.csv | python3 mapreduce/mapper_city_count.py | LC_ALL=C sort \
    | python3 mapreduce/reducer_sum.py > "$RESULTS/city_count.tsv")
cat "$RESULTS/city_count.tsv"
echo

echo "== Step 4: delivered revenue per city =="
cat "$OUT"/*/orders.csv | python3 mapreduce/mapper_city_revenue.py | LC_ALL=C sort \
    | python3 mapreduce/reducer_sum.py > "$RESULTS/city_revenue.tsv"
cat "$RESULTS/city_revenue.tsv"
echo

echo "== Step 5: same revenue job in the simulator, with and without a combiner =="
python3 mapreduce/mapreduce_sim.py "$OUT" --job revenue --splits 7
echo
python3 mapreduce/mapreduce_sim.py "$OUT" --job revenue --splits 7 --combiner
echo
echo "Compare the 'emitted ... pairs' lines: the combiner sends far fewer pairs"
echo "through the shuffle, and the final numbers are the same."
