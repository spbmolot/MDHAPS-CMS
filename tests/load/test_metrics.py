from run import pool_window, summarize_memory


def sample(pid, counts, timeouts=0):
    return {
        "pid": pid,
        "bounds_ms": [1, 10, 100],
        "timeouts": timeouts,
        "acquire": {"counts": counts, "total_ms": sum(counts) * 0.5},
        "wait": {"counts": [0, 0, 0, 0], "total_ms": 0.0},
    }


def test_aggregate_samples_before_quantiles_and_subtract_prior_phases():
    before = [sample(10, [0, 50, 0, 0], 1), sample(20, [1, 2, 3, 4])]
    after = [sample(20, [1, 12, 4, 5]), sample(10, [87, 50, 1, 0], 3)]
    window = pool_window(before, after)
    assert window["timeouts"] == 2
    assert window["acquire"] == {
        "count": 100,
        "total_ms": 50.0,
        "p50_upper_ms": 1,
        "p95_upper_ms": 10,
        "p99_upper_ms": 100,
    }
    assert window["wait"]["count"] == 0
    assert window["wait"]["p50_upper_ms"] is None


def test_do_not_combine_counters_on_restart_or_clip_overflow():
    start = sample(10, [1, 0, 0, 0])
    restarted = sample(11, [0, 0, 0, 0])
    assert pool_window([start], [restarted]) == {"processes_changed": True}
    end = sample(10, [1, 0, 0, 10])
    assert pool_window([start], [end])["acquire"]["p99_upper_ms"] is None


def test_memory_peak_includes_short_spike_and_growth_uses_disjoint_windows():
    report = summarize_memory(
        [{"api": value, "theme": 100} for value in [10, 12, 250, 15, 17]]
    )
    assert report["api"]["peak_mib"] == 250
    assert report["api"]["median_growth_mib"] == 5
    assert report["theme"]["median_growth_mib"] == 0
