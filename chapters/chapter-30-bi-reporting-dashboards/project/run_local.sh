#!/usr/bin/env bash
# Runs everything in this chapter and saves the outputs to results/.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p results
export PYTHONWARNINGS=ignore

python data/make_data.py                              | tee results/data.txt
python gold/build_gold.py                             | tee results/gold.txt
python -m pytest -q -p no:warnings tests 2>&1         | tee results/tests.txt
python dashboard/build_dashboard.py                   | tee results/dashboard.txt
python dashboard/checks.py                            | tee results/checks.txt
python dashboard/checks.py --break || true            # expected to fail: shows the checks catching problems
python dashboard/checks.py --break > results/checks_broken.txt || true
python reports/excel_report.py                        | tee results/excel.txt
python reports/pdf_report.py                          | tee results/pdf.txt
python reports/deliver.py --local                     | tee results/deliver.txt
python perf/perf_lab.py                               | tee results/perf.txt
python labs/lab_05_dax_equivalents.py                 | tee results/lab_05_dax.txt
python solutions/solutions.py                         > results/solutions_output.txt
tail -1 results/solutions_output.txt
python dashboard/build_dashboard.py > /dev/null       # rebuild after checks --break, so the saved page is the good one
echo "done: see results/ and open results/foodrun_exec_dashboard.html"
