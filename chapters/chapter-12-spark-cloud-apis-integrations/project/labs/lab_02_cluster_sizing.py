"""Lab 02: size a Spark cluster on paper, then estimate cost.

No Spark needed. The rules are the classic ones (YARN/EMR style executors); Databricks uses one executor per
worker node, so there "executor size" = "node size". Prices are ILLUSTRATIVE (⚠️ VERIFY current prices for
your region and platform before quoting them anywhere).
"""
import math

# node types: (name, vCPU, memory GB, on-demand $/hour)  <- illustrative numbers, not a price list
NODES = [("m-16x64 (general purpose)", 16, 64, 0.77), ("r-16x128 (memory optimised)", 16, 128, 1.01), ("c-16x32 (compute optimised)", 16, 32, 0.68)]


def executors_per_node(vcpu, mem_gb, cores_per_exec=5, os_cores=1, os_mem_gb=1, overhead=0.10):
    usable_cores = vcpu - os_cores
    n = usable_cores // cores_per_exec
    mem_per_exec_total = (mem_gb - os_mem_gb) / n
    heap = math.floor(mem_per_exec_total / (1 + overhead))
    return n, heap, round(mem_per_exec_total - heap, 1)


print("== 1. Executor layout per node (5 cores per executor, 1 core + 1 GB left for OS/daemons) ==")
for name, vcpu, mem, _ in NODES:
    n, heap, ovh = executors_per_node(vcpu, mem)
    unified = (heap - 0.3) * 0.6
    print(f"    {name:30s} {n} executors x 5 cores | --executor-memory {heap}g  overhead ~{ovh}g | unified memory/core ~{unified/5:.1f} GB")

print("\n== 2. How many cores for a job? (target ~128 MB per task, 2-3 waves of tasks) ==")
for data_gb in [10, 100, 1000]:
    tasks = math.ceil(data_gb * 1024 / 128)
    for waves in [3]:
        cores = math.ceil(tasks / waves)
        nodes = math.ceil(cores / 15)
        print(f"    input {data_gb:5d} GB -> {tasks:6d} tasks of 128 MB -> {cores:5d} cores for {waves} waves -> ~{nodes} nodes of 15 usable cores")

print("\n== 3. Cost of one daily run (illustrative prices; platform fee added as a % on top) ==")
def run_cost(nodes, price, hours, platform_pct):
    vm = nodes * price * hours
    return vm, vm * platform_pct
for label, nodes, hours in [("10 nodes x 2.0 h (before tuning)", 10, 2.0), ("10 nodes x 0.5 h (after tuning)", 10, 0.5), ("4 nodes x 1.0 h (smaller cluster)", 4, 1.0)]:
    vm, fee = run_cost(nodes, NODES[0][3], hours, 0.5)
    print(f"    {label:36s} VM ${vm:6.2f} + platform ~${fee:5.2f} = ${vm+fee:6.2f}/run  -> ${(vm+fee)*30:7.2f}/month")

print("\n== 4. Spot / preemptible workers (illustrative 60% discount, some re-run risk) ==")
od = 10 * NODES[0][3] * 1.0
spot = 1 * NODES[0][3] + 9 * NODES[0][3] * 0.4
print(f"    10 on-demand nodes, 1 h: ${od:.2f}   | driver on-demand + 9 spot workers: ${spot:.2f} ({(1-spot/od)*100:.0f}% cheaper)")
print("    Rule: keep the driver on-demand; use spot for workers of batch jobs that can retry; not for tight-SLA streaming.")
