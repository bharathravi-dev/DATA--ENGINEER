"""Housekeeping: compact small files with OPTIMIZE, then see what VACUUM would delete.

Every MERGE and append wrote a few small files. OPTIMIZE rewrites them into
fewer, bigger ones (and Z-orders silver by customer_id). VACUUM DRY RUN lists
what a real VACUUM would delete. With the default 7-day retention no data
file qualifies yet, because every file here is minutes old. (On silver the
list shows the _change_data folder path itself, not a data file.)
"""
from lakelib import BRONZE, GOLD, SILVER, get_spark

spark = get_spark("maintenance")


def num_files(path):
    return spark.sql("DESCRIBE DETAIL delta.`%s`" % path).collect()[0]["numFiles"]


for name, path, zorder in [("bronze", BRONZE, ""), ("silver", SILVER, " ZORDER BY (customer_id)"), ("gold", GOLD, "")]:
    before = num_files(path)
    m = spark.sql("OPTIMIZE delta.`%s`%s" % (path, zorder)).collect()[0]["metrics"]
    print("    %-6s OPTIMIZE%s: files %d -> %d (removed %d, added %d)"
          % (name, zorder, before, num_files(path), m["numFilesRemoved"], m["numFilesAdded"]))

for name, path in [("bronze", BRONZE), ("silver", SILVER), ("gold", GOLD)]:
    paths = [r[0] for r in spark.sql("VACUUM delta.`%s` DRY RUN" % path).collect()]
    print("    %-6s VACUUM DRY RUN (default 7 days): would delete %d path(s)" % (name, len(paths)))
    for p in paths:
        print("           ", p.split(path.rstrip("/") + "/")[-1])

print("    silver history:")
for r in spark.sql("DESCRIBE HISTORY delta.`%s`" % SILVER).orderBy("version").collect():
    print("      v%-2d %s" % (r["version"], r["operation"]))
