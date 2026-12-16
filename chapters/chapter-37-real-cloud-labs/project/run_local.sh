#!/usr/bin/env bash
# Everything in Chapter 37 that can run without a cloud account. About 1-2 minutes.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-python3}
if [ ! -d .venv ]; then
  "$PY" -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
P=.venv/bin/python
echo "=== 1. generate FoodRun raw data";            $P common/generate_data.py
echo "=== 2. five dialects vs the reference";        $P tools/check_sql.py | tail -1
echo "=== 3. the common-mistakes file must FAIL";    $P tools/check_sql.py --platform fabric --file fixtures/common_mistakes_tsql.sql | tail -1 || true
echo "=== 4. Glue job, locally";                     $P aws/glue/foodrun_silver_job.py --RAW_PATH data/raw --SILVER_PATH data/out/silver/orders --local 2>/dev/null | tail -1
echo "=== 5. Step Functions definition";             $P aws/stepfunctions/build_asl.py
echo "=== 6. IAM lint";                              $P aws/iam/export_policies.py > /dev/null && $P tools/lint_iam.py aws/iam/*.json
echo "=== 7. guard rails";                           $P tools/check_guardrails.py | tail -1
echo "=== 8. cost estimate";                         $P tools/cost_estimator.py > /dev/null && echo "results/cost_estimate.md"
echo "=== 9. mini project";                          $P mini_project/foodrun_multicloud_report.py | tail -1
echo "=== 10. solutions";                            $P solutions/solutions.py | tail -1
echo "=== 11. tests";                                $P -m pytest
if command -v terraform > /dev/null || [ -n "${TERRAFORM_BIN:-}" ]; then
  echo "=== 12. terraform fmt + validate";           ./tools/tf_check.sh
else
  echo "=== 12. terraform not installed: skipped (see tools/tf_check.sh)"
fi
