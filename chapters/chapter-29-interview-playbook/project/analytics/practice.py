"""Practise the 21 problems: read a prompt, write your SQL in a file, check it.

    python analytics/practice.py list
    python analytics/practice.py prompt P05
    python analytics/practice.py check P05 my_p05.sql     # compares with the reference answer
    python analytics/practice.py answer P05               # only after you tried!
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import connect, frames, same  # noqa: E402
from problems import PROBLEMS  # noqa: E402

BY_ID = {p.pid: p for p in PROBLEMS}


def main(argv: list[str]) -> int:
    if not argv or argv[0] == "list":
        for p in PROBLEMS:
            print(f"{p.pid}  {p.title}")
        return 0
    cmd, pid = argv[0], argv[1].upper()
    p = BY_ID[pid]
    if cmd == "prompt":
        print(f"{p.pid} {p.title}\n{p.prompt}\nTables: users, events, orders, assignments, restaurants")
    elif cmd == "answer":
        print(p.sql.strip())
    elif cmd == "check":
        sql = Path(argv[2]).read_text()
        got = connect().execute(sql).df()
        want = p.ref(frames())
        try:
            ok = same(got, want)
        except AssertionError as e:
            print(f"✗ {e}")
            return 1
        print("✓ correct" if ok else f"✗ different result\nyours:\n{got.head(8)}\nexpected:\n{want.head(8)}")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
