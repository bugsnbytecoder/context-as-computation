from __future__ import annotations

import platform
import resource
import time
from typing import Any


def hardware_snapshot() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python": platform.python_version(),
    }


class Stopwatch:
    def __init__(self) -> None:
        self.start = time.perf_counter()

    def elapsed(self) -> float:
        return time.perf_counter() - self.start


def measure_latency(fn):
    sw = Stopwatch()
    result = fn()
    return result, sw.elapsed()


def peak_process_rss_bytes() -> int:
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def metal_unsupported() -> dict[str, Any]:
    return {"peak_metal_memory_gb": None, "supported": False}


def energy_unsupported() -> dict:
    return {"supported": False, "joules": None}
