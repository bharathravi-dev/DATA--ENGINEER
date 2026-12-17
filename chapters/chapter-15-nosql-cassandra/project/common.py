"""Shared helpers for Chapter 15 (Cassandra). The cluster comes from ./cassandra/start_cluster.sh [1|3]."""
import os
import subprocess
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE / "work"
CASS_HOME = WORK / "apache-cassandra-5.0.9"
NODES = ["127.0.0.1", "127.0.0.2", "127.0.0.3"]
warnings.filterwarnings("ignore")


def cluster(contact_points=None, pin=None, **kw):
    """Return a cassandra-driver Cluster. pin='127.0.0.3' sends every request to that node as coordinator."""
    from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
    from cassandra.policies import WhiteListRoundRobinPolicy, RoundRobinPolicy
    lbp = WhiteListRoundRobinPolicy([pin]) if pin else RoundRobinPolicy()
    prof = ExecutionProfile(load_balancing_policy=lbp, request_timeout=30)
    return Cluster(contact_points or ([pin] if pin else up_nodes()), execution_profiles={EXEC_PROFILE_DEFAULT: prof},
                   protocol_version=5, **kw)


def session(keyspace=None, **kw):
    s = cluster(**kw).connect()
    if keyspace:
        s.set_keyspace(keyspace)
    return s


def up_nodes():
    import socket
    out = []
    for ip in NODES:
        try:
            socket.create_connection((ip, 9042), timeout=0.5).close()
            out.append(ip)
        except OSError:
            pass
    return out


def nodetool(*args, node=1):
    env = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")}
    env["CASSANDRA_CONF"] = str(WORK / f"node{node}" / "conf")
    r = subprocess.run([str(CASS_HOME / "bin" / "nodetool"), "-p", str(7198 + node), *args],
                       capture_output=True, text=True, env=env)
    out = (r.stdout + r.stderr).splitlines()
    return "\n".join(l for l in out if not l.startswith(("WARNING", "Picked up"))).strip()


def stop_node(i):
    pidf = WORK / f"node{i}" / "pid"
    pid = int(pidf.read_text())
    os.kill(pid, 15)
    for _ in range(60):
        try:
            os.kill(pid, 0)
            time.sleep(0.5)
        except OSError:
            break
    pidf.unlink(missing_ok=True)
    time.sleep(3)


def start_nodes(n=3):
    env = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")}
    subprocess.run([str(HERE / "cassandra" / "start_cluster.sh"), str(n)], check=True, capture_output=True, env=env)
    time.sleep(5)


def wait_all_up(s, n=3, timeout=90):
    """Wait until the driver sees n nodes up (after a restart, gossip takes a few seconds)."""
    end = time.time() + timeout
    while time.time() < end:
        if sum(1 for h in s.cluster.metadata.all_hosts() if h.is_up) >= n:
            return True
        time.sleep(1)
    return False


def recreate_keyspace(s, ks, rf=1):
    s.execute(f"DROP KEYSPACE IF EXISTS {ks}")
    s.execute(f"CREATE KEYSPACE {ks} WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': {rf}}}")
    s.set_keyspace(ks)


def rows(result):
    return [tuple(r) for r in result]
