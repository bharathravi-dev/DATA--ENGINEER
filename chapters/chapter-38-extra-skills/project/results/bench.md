| rows | engine | first run (s) | warm run (s) | peak memory (MB) |
|---:|---|---:|---:|---:|
| 1,000,000 | pandas | 1.33 | 0.91 | 556 |
| 1,000,000 | polars | 0.29 | 0.06 | 165 |
| 1,000,000 | duckdb | 0.33 | 0.21 | 72 |
| 1,000,000 | pyspark | 10.18 | 1.57 | 1175 |
| 5,000,000 | pandas | 4.61 | 4.40 | 1837 |
| 5,000,000 | polars | 0.40 | 0.24 | 401 |
| 5,000,000 | duckdb | 0.42 | 0.37 | 96 |
| 5,000,000 | pyspark | 10.70 | 2.56 | 1771 |
| 20,000,000 | pandas | 18.36 | 18.20 | 6434 |
| 20,000,000 | polars | 1.09 | 0.95 | 897 |
| 20,000,000 | duckdb | 1.05 | 0.80 | 118 |
| 20,000,000 | pyspark | 13.86 | 3.82 | 3011 |

All engines returned identical answers at every size.
