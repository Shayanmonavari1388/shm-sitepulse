"""Built-in periodic checks: repeat a multi-site round on an interval.

The loop is deliberately small and testable: the caller supplies one
``run_round`` callable (check every site, save history, send alerts) and
this module owns the timing.  Rounds are spaced start-to-start, so a slow
round shortens the following sleep instead of drifting the schedule, and
Ctrl+C stops cleanly between (or during) rounds without a traceback.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class WatchResult:
    """Outcome of a watch session."""

    rounds: int = 0
    stopped_early: bool = False
    round_summaries: list[dict] = field(default_factory=list)


def next_sleep(interval_seconds: float, elapsed_seconds: float) -> float:
    """Sleep needed so rounds start ``interval_seconds`` apart.

    A round that took longer than the interval sleeps zero (the next
    round starts immediately) instead of accumulating debt.
    """
    if interval_seconds <= 0:
        raise ValueError("interval must be positive")
    return max(0.0, interval_seconds - max(0.0, elapsed_seconds))


def run_watch(
    run_round: Callable[[int], dict],
    *,
    interval_seconds: float = 300.0,
    iterations: int | None = None,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
    on_round: Callable[[int, dict, datetime], None] | None = None,
) -> WatchResult:
    """Run ``run_round(round_number)`` repeatedly until done or Ctrl+C.

    ``iterations=None`` means run forever (until KeyboardInterrupt).
    Each round returns a summary dict (see ``report.summarize``); the
    summaries are collected in the result.  ``on_round`` is called after
    every finished round with the round number, its summary and the
    round's UTC start time, which is how the CLI prints live progress.
    """
    if interval_seconds <= 0:
        raise ValueError("interval must be positive")
    if iterations is not None and iterations < 1:
        raise ValueError("iterations must be at least 1")

    result = WatchResult()
    round_number = 0
    try:
        while iterations is None or round_number < iterations:
            round_number += 1
            started_at = datetime.now(timezone.utc)
            started = monotonic()
            summary = run_round(round_number)
            result.rounds += 1
            result.round_summaries.append(summary)
            if on_round is not None:
                on_round(round_number, summary, started_at)
            if iterations is not None and round_number >= iterations:
                break
            sleep(next_sleep(interval_seconds, monotonic() - started))
    except KeyboardInterrupt:
        result.stopped_early = True
    return result
