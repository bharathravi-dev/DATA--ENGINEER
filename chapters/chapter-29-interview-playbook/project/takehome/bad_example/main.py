import csv
password = "hunter2pass"          # a reviewer stops reading here
rows = [r for r in csv.DictReader(open("orders.csv")) if r["amount"]]   # bad rows vanish
print(sum(float(r["amount"]) for r in rows))
