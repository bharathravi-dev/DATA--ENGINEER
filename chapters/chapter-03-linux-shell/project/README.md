# ingest.sh: Chapter 3 Mini Project

A production-style bash script that validates daily landing files and publishes them as date partitions. Portable across Linux (bash 5) and macOS (bash 3.2).

The full walkthrough is in [../17-mini-project-shell-pipeline.md](../17-mini-project-shell-pipeline.md).

## Quick start
```bash
cd chapters/chapter-03-linux-shell
mkdir -p /tmp/ingest-demo/landing && cp practice-data/landing/* /tmp/ingest-demo/landing/   # work on a COPY: the script moves files
./project/ingest.sh --landing /tmp/ingest-demo/landing --output /tmp/ingest-demo/out
./project/ingest.sh --help
bash project/tests/test_ingest.sh       # 28 checks
```

## Exit codes
`0` all OK / nothing to do / another run active · `1` at least one file failed validation · `2` usage error

## Output layout
```
OUTPUT/clean/dt=YYYY-MM-DD/orders.csv      published good rows
OUTPUT/rejects/dt=YYYY-MM-DD/rejects.csv   bad rows + reason
OUTPUT/archive/YYYY-MM-DD/<file>           processed sources
OUTPUT/error/<file> + <file>.reason        rejected files
OUTPUT/logs/ingest.log                     run log
```
