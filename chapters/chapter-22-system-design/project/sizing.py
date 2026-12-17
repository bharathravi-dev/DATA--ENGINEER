"""Back-of-the-envelope sizing helpers used in every Chapter 22 design.
All numbers are estimates: the point is the order of magnitude and showing the arithmetic."""
from dataclasses import dataclass

SECONDS_PER_DAY = 86_400


def human_bytes(n):
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if abs(n) < 1000:
            return f"{n:,.1f} {unit}"
        n /= 1000
    return f"{n:,.1f} EB"


@dataclass
class Workload:
    name: str
    events_per_day: float
    bytes_per_event: float          # raw (JSON) size
    peak_factor: float = 3.0        # peak rate / average rate
    compression: float = 8.0        # JSON -> Parquet/Delta (columnar + zstd/snappy); 5-10x typical
    retention_days: int = 365
    replicas: float = 1.0           # object storage durability is built in; Kafka replicas = 3

    @property
    def avg_eps(self):
        return self.events_per_day / SECONDS_PER_DAY

    @property
    def peak_eps(self):
        return self.avg_eps * self.peak_factor

    @property
    def raw_per_day(self):
        return self.events_per_day * self.bytes_per_event

    @property
    def stored_per_day(self):
        return self.raw_per_day / self.compression

    def stored_total(self, days=None):
        return self.stored_per_day * (days or self.retention_days) * self.replicas

    def ingress_mb_s(self, peak=True):
        return (self.peak_eps if peak else self.avg_eps) * self.bytes_per_event / 1e6

    def files_per_day(self, target_file_mb=256):
        return max(1, round(self.stored_per_day / (target_file_mb * 1e6)))

    def kafka_partitions(self, mb_s_per_partition=5.0):
        """Rule of thumb: plan ~5-10 MB/s per partition per direction ⚠️ VERIFY on your cluster."""
        return max(1, int(-(-self.ingress_mb_s() // mb_s_per_partition)))

    def report(self):
        return {
            "workload": self.name,
            "avg events/s": round(self.avg_eps),
            "peak events/s": round(self.peak_eps),
            "peak ingress MB/s": round(self.ingress_mb_s(), 1),
            "raw per day": human_bytes(self.raw_per_day),
            "stored per day (compressed)": human_bytes(self.stored_per_day),
            f"stored for {self.retention_days} days": human_bytes(self.stored_total()),
            "256 MB files per day": self.files_per_day(),
            "Kafka partitions (5 MB/s each)": self.kafka_partitions(),
        }


def spark_cores_needed(bytes_to_process, mb_s_per_core=50, minutes=60):
    """Cores to scan/transform bytes within a time budget at an assumed per-core throughput ⚠️ VERIFY by benchmark."""
    seconds = minutes * 60
    return max(1, int(-(-bytes_to_process / (mb_s_per_core * 1e6 * seconds) // 1)))


def monthly_storage_cost(bytes_stored, usd_per_gb_month=0.023):
    """Example object-storage price (standard tier) ⚠️ VERIFY current regional pricing."""
    return bytes_stored / 1e9 * usd_per_gb_month
