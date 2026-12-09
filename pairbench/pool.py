"""Thread pool for paid API calls that stops spending when the main loop fails.

A plain `with ThreadPoolExecutor()` block waits for every queued job on exit, even when the loop
that records results has crashed. Queued API calls then keep running and are billed, with their
replies discarded (this happened on 2026-12-09, see ERROR_LOG.md). paid_pool cancels all queued
jobs on any exception; only calls already in flight (at most `workers`) still finish.
"""
import concurrent.futures as cf
from contextlib import contextmanager


@contextmanager
def paid_pool(workers: int):
    ex = cf.ThreadPoolExecutor(max_workers=workers)
    try:
        yield ex
    except BaseException:
        ex.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        ex.shutdown(wait=True)
