"""Resource gate from /proc (Linux): 1-minute load per CPU and MemAvailable. No psutil."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Snapshot:
    load1: float
    cpus: int
    mem_total_mb: int
    mem_available_mb: int

    @property
    def load_per_cpu(self) -> float:
        return self.load1 / max(self.cpus, 1)

    def as_dict(self) -> dict[str, float | int]:
        return {
            "load1": round(self.load1, 2),
            "cpus": self.cpus,
            "load_per_cpu": round(self.load_per_cpu, 2),
            "mem_total_mb": self.mem_total_mb,
            "mem_available_mb": self.mem_available_mb,
        }


def read(proc: Path = Path("/proc")) -> Snapshot:
    """Raises ``OSError``/``ValueError`` if /proc is missing or unreadable (callers then refuse
    heavy work rather than guess)."""
    load1 = float((proc / "loadavg").read_text().split()[0])
    mem: dict[str, int] = {}
    for line in (proc / "meminfo").read_text().splitlines():
        k, _, v = line.partition(":")
        if k in ("MemTotal", "MemAvailable"):
            mem[k] = int(v.split()[0]) // 1024
    if "MemTotal" not in mem or "MemAvailable" not in mem:
        raise ValueError("meminfo without MemTotal/MemAvailable")
    return Snapshot(load1, os.cpu_count() or 1, mem["MemTotal"], mem["MemAvailable"])


def gate(snap: Snapshot | None, max_load_per_cpu: float, min_mem_mb: int) -> str | None:
    """None when the class may start a job, else the reason it waits."""
    if snap is None:
        return "resources unknown"
    if snap.load_per_cpu > max_load_per_cpu:
        return f"load {snap.load_per_cpu:.2f}/cpu > {max_load_per_cpu}"
    if snap.mem_available_mb < min_mem_mb:
        return f"memory {snap.mem_available_mb} MB < {min_mem_mb} MB"
    return None
