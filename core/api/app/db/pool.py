"""Bounded, per-process PostgreSQL connection metrics."""

import os
from bisect import bisect_left
from time import perf_counter_ns

from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.pool import AsyncAdaptedQueuePool
from sqlalchemy.util.queue import AsyncAdaptedQueue

# Disjoint buckets. The last bucket counts values above the largest bound.
BOUNDS_MS = (0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2500, 5000, 10000, 30000)


class Histogram:
    def __init__(self):
        self.counts = [0] * (len(BOUNDS_MS) + 1)
        self.total_ns = 0
        self.max_ns = 0

    def observe(self, elapsed_ns):
        self.counts[bisect_left(BOUNDS_MS, elapsed_ns / 1e6)] += 1
        self.total_ns += elapsed_ns
        self.max_ns = max(self.max_ns, elapsed_ns)

    def snapshot(self):
        return {
            "counts": self.counts.copy(),
            "total_ms": self.total_ns / 1e6,
            "max_ms": self.max_ns / 1e6,
        }


class _MeasuredQueue(AsyncAdaptedQueue):
    """Time only a blocking wait for a returned connection, excluding connect and pre-ping."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.wait = Histogram()
        self.waiting = 0

    def get(self, block=True, timeout=None):
        if not block or not self.empty():
            return super().get(block, timeout)
        start = perf_counter_ns()
        self.waiting += 1
        try:
            return super().get(block, timeout)
        finally:
            self.waiting -= 1
            self.wait.observe(perf_counter_ns() - start)


class MeasuredPool(AsyncAdaptedQueuePool):
    # SQLAlchemy 2.0's queue class hook is internal. Exercise the blocking,
    # timeout and cancellation paths when updating the pinned dependency.
    _queue_class = _MeasuredQueue

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.acquire = Histogram()
        self.timeouts = 0
        self.peak = 0

    def connect(self):
        start = perf_counter_ns()
        try:
            connection = super().connect()
            self.peak = max(self.peak, self.checkedout())
            return connection
        except PoolTimeout:
            self.timeouts += 1
            raise
        finally:
            self.acquire.observe(perf_counter_ns() - start)

    def snapshot(self):
        return {
            "pid": os.getpid(),
            "size": self.size(),
            "in_use": self.checkedout(),
            "peak_in_use": self.peak,
            "waiting": self._pool.waiting,
            "timeouts": self.timeouts,
            "bounds_ms": BOUNDS_MS,
            "acquire": self.acquire.snapshot(),
            "wait": self._pool.wait.snapshot(),
        }
