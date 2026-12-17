"""Stacks, queues and heaps."""
import heapq
from collections import deque


def valid_brackets(s):
    """Balanced (), [], {}. O(n) with a stack."""
    pairs, st = {")": "(", "]": "[", "}": "{"}, []
    for ch in s:
        if ch in "([{":
            st.append(ch)
        elif ch in pairs:
            if not st or st.pop() != pairs[ch]:
                return False
    return not st


def daily_temperatures(temps):
    """Days until a warmer day (0 if none). O(n) with a monotonic stack: 'next greater element'."""
    out, st = [0] * len(temps), []
    for i, t in enumerate(temps):
        while st and temps[st[-1]] < t:
            j = st.pop()
            out[j] = i - j
        st.append(i)
    return out


def eval_rpn(tokens):
    """Evaluate reverse Polish notation (integer division truncates toward zero). O(n)."""
    st = []
    for tok in tokens:
        if tok in "+-*/" and len(tok) == 1:
            b, a = st.pop(), st.pop()
            st.append(a + b if tok == "+" else a - b if tok == "-" else a * b if tok == "*" else int(a / b))
        else:
            st.append(int(tok))
    return st[0]


class MinStack:
    """push/pop/top/get_min all O(1)."""

    def __init__(self):
        self.st = []

    def push(self, x):
        self.st.append((x, min(x, self.st[-1][1]) if self.st else x))

    def pop(self):
        return self.st.pop()[0]

    def top(self):
        return self.st[-1][0]

    def get_min(self):
        return self.st[-1][1]


class QueueFromStacks:
    """FIFO queue from two stacks; amortised O(1)."""

    def __init__(self):
        self.inbox, self.outbox = [], []

    def push(self, x):
        self.inbox.append(x)

    def pop(self):
        if not self.outbox:
            while self.inbox:
                self.outbox.append(self.inbox.pop())
        return self.outbox.pop()


def simplify_path(path):
    """Unix path simplification with a stack."""
    st = []
    for part in path.split("/"):
        if part == "..":
            if st:
                st.pop()
        elif part and part != ".":
            st.append(part)
    return "/" + "/".join(st)


def merge_k_sorted(lists):
    """Merge k sorted lists with a heap: how external merge sort and compaction merge sorted files. O(N log k)."""
    h = [(lst[0], i, 0) for i, lst in enumerate(lists) if lst]
    heapq.heapify(h)
    out = []
    while h:
        v, i, j = heapq.heappop(h)
        out.append(v)
        if j + 1 < len(lists[i]):
            heapq.heappush(h, (lists[i][j + 1], i, j + 1))
    return out


def task_order_bfs(deps):
    """Topological order of tasks {task: [upstream,...]} (an Airflow DAG); raises on a cycle. Kahn's algorithm with a queue."""
    indeg = {t: 0 for t in deps}
    down = {t: [] for t in deps}
    for t, ups in deps.items():
        for u in ups:
            indeg.setdefault(u, 0)
            down.setdefault(u, [])
            down[u].append(t)
            indeg[t] += 1
    q = deque(sorted(t for t, d in indeg.items() if d == 0))
    order = []
    while q:
        t = q.popleft()
        order.append(t)
        for d in sorted(down[t]):
            indeg[d] -= 1
            if indeg[d] == 0:
                q.append(d)
    if len(order) != len(indeg):
        raise ValueError("cycle in task dependencies")
    return order
