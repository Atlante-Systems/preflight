"""Run checks and turn failures into reportable results.

Built-in checks are independent and read-only, so they can run concurrently.
The results list always follows the order of the input checks, regardless of
which check finishes first. Set ``PREFLIGHT_JOBS=1`` to force sequential runs.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Iterable

from .models import CheckResult
from .registry import Check

DEFAULT_WORKERS = 4

StartCallback = Callable[[Check], None]
ProgressCallback = Callable[[int, int, Check], None]


def default_workers() -> int:
    """Concurrency from ``PREFLIGHT_JOBS``, clamped to a sane minimum."""
    try:
        return max(1, int(os.environ.get("PREFLIGHT_JOBS", str(DEFAULT_WORKERS))))
    except ValueError:
        return DEFAULT_WORKERS


def _run_one(check: Check) -> CheckResult:
    try:
        return CheckResult(check.check_id, check.title, check.run())
    except Exception as exc:  # a broken check must not hide the other results
        return CheckResult(
            check.check_id,
            check.title,
            [],
            error=f"{type(exc).__name__}: {exc}",
        )


def run_checks(
    checks: Iterable[Check],
    *,
    on_start: StartCallback | None = None,
    on_progress: ProgressCallback | None = None,
    max_workers: int | None = None,
) -> list[CheckResult]:
    """Run checks, optionally concurrently, preserving input order."""
    items = list(checks)
    if not items:
        return []

    workers = default_workers() if max_workers is None else max(1, max_workers)
    workers = min(workers, len(items))

    if workers == 1:
        results: list[CheckResult] = []
        for index, check in enumerate(items, start=1):
            if on_start is not None:
                on_start(check)
            results.append(_run_one(check))
            if on_progress is not None:
                on_progress(index, len(items), check)
        return results

    ordered: list[CheckResult | None] = [None] * len(items)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {}
        for index, check in enumerate(items):
            if on_start is not None:
                on_start(check)
            futures[pool.submit(_run_one, check)] = index

        completed = 0
        for future in as_completed(futures):
            index = futures[future]
            ordered[index] = future.result()
            completed += 1
            if on_progress is not None:
                on_progress(completed, len(items), items[index])

    return [result for result in ordered if result is not None]
