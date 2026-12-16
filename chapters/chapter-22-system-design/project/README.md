# Chapter 22 project: system design labs

| File | What |
|---|---|
| [sizing.py](sizing.py) | back-of-the-envelope helpers: events/s, MB/s, storage, files, Kafka partitions, cores, storage cost |
| [common.py](common.py) | deterministic FoodRun clickstream generators (list and vectorised DataFrame versions) |
| [labs/](labs/) | 01 capacity estimation · 02 batch 1B events/day (scaled) · 03 real-time clickstream · 04 CDC into lakehouse · 05 e-commerce warehouse · 06 real-time fraud · 07 Hadoop migration reconciliation |
| [design_review.py](design_review.py) | checks a Markdown design for the 13 points interviewers probe |
| [designs/foodrun_platform.md](designs/foodrun_platform.md) | sample answer for the mini project; put your own designs next to it |
| [tests/test_design.py](tests/test_design.py) | 9 tests: sizing arithmetic, the reviewer, and the labs' built-in correctness checks |
| [solutions/solutions.py](solutions/solutions.py) | checked solutions for exercises 2, 6, 9, 12, 16 |
| [labs/more_*.py](labs/) | Part 2 designs: 01 ad attribution · 02 IoT time series · 03 multi-tenant · 04 feature platform · 05 logging · 06 GDPR deletion · 07 multi-region (`run_more_labs.sh`, extra packages in `requirements-more.txt`) |
| [results/](results/) | outputs from the run on 2026-12-15; Part 2 outputs in `results/more/` |

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
./run_labs.sh                                  # all labs -> results/labs/
./run_local.sh                                 # tests, design review, solutions -> results/
pip install -r requirements-more.txt && ./run_more_labs.sh   # Part 2 labs -> results/more/
python design_review.py designs/my_design.md   # check your own design
```
Generated data goes to `work/` (git-ignored, safe to delete).
