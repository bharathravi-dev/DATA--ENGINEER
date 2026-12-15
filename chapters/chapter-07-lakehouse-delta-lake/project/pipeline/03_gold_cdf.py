"""Gold: daily revenue per city, updated from silver's change data feed.

Gold remembers the last silver version it processed (lake/_state/). Each run
reads only the changes after that version, finds which order dates they touch,
and rebuilds only those dates. The logic is in lakelib.update_gold().
"""
from lakelib import get_spark, show_gold, update_gold

spark = get_spark("gold")
update_gold(spark)
show_gold(spark)
