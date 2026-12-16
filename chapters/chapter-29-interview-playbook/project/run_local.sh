#!/usr/bin/env bash
# Runs everything in this chapter and saves the outputs to results/.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
export PYTHONWARNINGS=ignore

python data/make_data.py                                       | tee results/data.txt
python -m pytest -q -p no:warnings tests 2>&1 | grep -vE "WARN|log4j|setLogLevel|JAVA" | tee results/tests.txt
python solutions/solutions.py 2>/dev/null | grep -vE "WARN|log4j|setLogLevel"   | tee results/solutions.txt
python analytics/ai_review.py                                   | tee results/ai_review.txt
python takehome/grade_takehome.py takehome/template             | tee results/grade_template.txt
python takehome/grade_takehome.py takehome/bad_example          | tee results/grade_bad_example.txt
(cd takehome/template && python src/make_sample.py >/dev/null && python src/pipeline.py --input sample_data --db out/foodrun.duckdb > sample_output.txt 2>/dev/null)
python mock/mock_loop.py --track product --level senior --seed 7 --out results/mock_loop_product_senior.md
python mock/mock_loop.py --track service --level mid --seed 7 --out results/mock_loop_service_mid.md
python tools/question_index.py index
for p in P01 P05 P07 P10 P15 P16 P17; do
  python analytics/practice.py answer $p > /tmp/_ans.sql
  printf "%s " "$p"; python analytics/practice.py check $p /tmp/_ans.sql
done | tee results/practice_check.txt
rm -rf takehome/template/out takehome/template/.pytest_cache
echo "done: see results/"
