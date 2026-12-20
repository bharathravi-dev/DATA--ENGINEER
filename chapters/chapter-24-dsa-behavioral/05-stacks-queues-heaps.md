# 05: Stacks, Queues and Heaps

> A stack remembers the most recent unfinished thing; a queue processes in arrival order; a heap always gives you the smallest. With these three you can parse, schedule, merge and order almost anything, including Airflow DAGs.

**Code:** [project/dsa/stacks_queues.py](project/dsa/stacks_queues.py)

---

## 1. Stacks (Python `list`: `append`, `pop`)
| Function | Idea |
|---|---|
| `valid_brackets` | push openers, pop on closers and check they match |
| `daily_temperatures` | **monotonic stack**: indices waiting for a warmer day; pop while the current one is warmer ("next greater element") |
| `eval_rpn` | push numbers, pop two on an operator |
| `MinStack` | store (value, min so far) pairs for O(1) `get_min` |
| `simplify_path` | push folder names, pop on `..` |

## 2. Queues (`collections.deque`: `append`, `popleft`)
- `QueueFromStacks`: two stacks give amortised O(1) FIFO (a classic design question).
- BFS uses a queue; `task_order_bfs` is **Kahn's topological sort**: start with tasks that have no upstreams, release downstream tasks as their in-degree drops to zero, and detect cycles when tasks are left over. That's what Airflow does with your DAG (Ch 16).

## 3. Heaps (`heapq`)
- `heappush`, `heappop`, `heapify`, `heappushpop`; min-heap only (push `-x` for max).
- `merge_k_sorted`: keep one head per list in a heap: O(N log k). That's how external merge sort, LSM-tree compaction (Cassandra, Ch 15) and merging sorted files work.
- Top-k per group (lesson 06), scheduling by priority, running median (two heaps).

## 4. Spotting the pattern
| Clue in the problem | Reach for |
|---|---|
| matching pairs, nesting, undo | stack |
| "next greater/smaller", spans | monotonic stack |
| process in order, levels, shortest steps | queue / BFS |
| k smallest/largest, merge sorted, schedule | heap |
| dependencies, order of tasks | topological sort |

## Practice (LeetCode names)
Valid Parentheses (20), Min Stack (155), Evaluate Reverse Polish Notation (150), Daily Temperatures (739), Next Greater Element I (496), Implement Queue using Stacks (232), Simplify Path (71), Car Fleet (853), Largest Rectangle in Histogram (84, stretch), Merge k Sorted Lists (23), Course Schedule (207), Course Schedule II (210), Task Scheduler (621), Find Median from Data Stream (295), Last Stone Weight (1046).

---

**Next:** [06: Data Engineering Coding Problems](06-data-engineering-coding-problems.md)
