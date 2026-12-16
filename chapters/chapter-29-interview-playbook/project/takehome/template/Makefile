.PHONY: sample run test
sample:
	python src/make_sample.py
run:
	python src/pipeline.py --input sample_data --db out/foodrun.duckdb | tee sample_output.txt
test:
	python -m pytest -q tests
