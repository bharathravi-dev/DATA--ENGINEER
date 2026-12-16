"""Lab 05: how Snowflake streams and tasks behave, simulated in Python.

fakesnow can't run CREATE STREAM / CREATE TASK, so this models the rules you get
asked about. The real SQL is in snowflake_sql/05_streams_tasks_dynamic_tables.sql.

Rules modelled:
1. A stream is an *offset* (a table version). It stores no data.
2. Selecting from a stream does NOT move the offset. Consuming it in a DML
   statement (INSERT/MERGE ... FROM stream) that commits DOES.
3. Rows show the net change since the offset: an insert then update of the same
   row is one INSERT; an update is DELETE + INSERT with METADATA$ISUPDATE = TRUE.
4. A task with WHEN SYSTEM$STREAM_HAS_DATA('s') is skipped (no warehouse cost) when empty.
"""
from __future__ import annotations

import copy


class Table:
    def __init__(self, key: str):
        self.key, self.versions = key, [{}]

    def _commit(self, rows: dict) -> None:
        self.versions.append(rows)

    def upsert(self, *rows: dict) -> None:
        cur = copy.deepcopy(self.versions[-1])
        for r in rows:
            cur[r[self.key]] = r
        self._commit(cur)

    def delete(self, *keys) -> None:
        cur = copy.deepcopy(self.versions[-1])
        for k in keys:
            cur.pop(k, None)
        self._commit(cur)

    @property
    def version(self) -> int:
        return len(self.versions) - 1


class Stream:
    def __init__(self, table: Table):
        self.table, self.offset = table, table.version

    def changes(self) -> list[dict]:
        old, new = self.table.versions[self.offset], self.table.versions[-1]
        out = []
        for k in sorted(set(old) | set(new)):
            a, b = old.get(k), new.get(k)
            if a == b:
                continue
            if a is None:
                out.append({**b, "METADATA$ACTION": "INSERT", "METADATA$ISUPDATE": False})
            elif b is None:
                out.append({**a, "METADATA$ACTION": "DELETE", "METADATA$ISUPDATE": False})
            else:
                out.append({**a, "METADATA$ACTION": "DELETE", "METADATA$ISUPDATE": True})
                out.append({**b, "METADATA$ACTION": "INSERT", "METADATA$ISUPDATE": True})
        return out

    def has_data(self) -> bool:
        return bool(self.changes())

    def consume(self) -> list[dict]:
        """What INSERT/MERGE ... FROM stream does: read the changes, then advance the offset on commit."""
        rows = self.changes()
        self.offset = self.table.version
        return rows


def fmt(rows):
    return [(r["order_id"], r["status"], r["METADATA$ACTION"], r["METADATA$ISUPDATE"]) for r in rows]


def main() -> dict:
    orders = Table("order_id")
    s = Stream(orders)
    orders.upsert({"order_id": 1, "status": "placed"}, {"order_id": 2, "status": "placed"})
    orders.upsert({"order_id": 1, "status": "delivered"})                       # insert + update, same window
    print("1) after insert of 1,2 and update of 1:", fmt(s.changes()))
    print("   SELECT again, offset unchanged:      ", len(s.changes()), "rows")
    consumed = s.consume()
    print("2) MERGE INTO fact FROM stream consumed", len(consumed), "rows; stream now has data:", s.has_data())
    orders.upsert({"order_id": 2, "status": "cancelled"})
    orders.delete(1)
    print("3) update of 2 and delete of 1:         ", fmt(s.changes()))

    runs = []
    for minute in range(4):                                                   # task every minute
        if s.has_data():
            runs.append((minute, "RUN", len(s.consume())))
        else:
            runs.append((minute, "SKIPPED (no warehouse started)", 0))
        if minute == 2:
            orders.upsert({"order_id": 3, "status": "placed"})
    print("4) task WHEN SYSTEM$STREAM_HAS_DATA, every minute:")
    for r in runs:
        print("   minute", *r)
    return {"first": fmt(consumed), "runs": runs}


if __name__ == "__main__":
    main()
