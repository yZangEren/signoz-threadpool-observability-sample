from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import copy_context
from time import perf_counter
from typing import Any, Callable, ParamSpec, TypeVar


P = ParamSpec("P")
R = TypeVar("R")


class ExecutorMetrics:
    def __init__(self, meter: Any) -> None:
        self.submitted = meter.create_counter(
            "python.executor.tasks.submitted",
            unit="{task}",
            description="Tasks submitted to the executor.",
        )
        self.completed = meter.create_counter(
            "python.executor.tasks.completed",
            unit="{task}",
            description="Tasks completed by outcome.",
        )
        self.rejected = meter.create_counter(
            "python.executor.tasks.rejected",
            unit="{task}",
            description="Tasks rejected before execution.",
        )
        self.pending = meter.create_up_down_counter(
            "python.executor.tasks.pending",
            unit="{task}",
            description="Tasks waiting for a worker.",
        )
        self.active = meter.create_up_down_counter(
            "python.executor.tasks.active",
            unit="{task}",
            description="Tasks currently running.",
        )
        self.queue_wait = meter.create_histogram(
            "python.executor.queue.wait",
            unit="s",
            description="Time between submission and execution.",
        )
        self.task_duration = meter.create_histogram(
            "python.executor.task.duration",
            unit="s",
            description="Task execution time after a worker starts it.",
        )


class InstrumentedExecutor:
    def __init__(
        self,
        *,
        max_workers: int,
        meter: Any,
        thread_name_prefix: str = "observed-worker",
    ) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix=thread_name_prefix,
        )
        self._metrics = ExecutorMetrics(meter)

    def submit(
        self,
        task_name: str,
        fn: Callable[P, R],
        /,
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> Future[R]:
        if not task_name.strip():
            raise ValueError("task_name must be a stable, non-empty label")

        attributes = {"task.name": task_name}
        queued_at = perf_counter()
        context = copy_context()

        self._metrics.submitted.add(1, attributes)
        self._metrics.pending.add(1, attributes)

        def run() -> R:
            started_at = perf_counter()
            self._metrics.pending.add(-1, attributes)
            self._metrics.active.add(1, attributes)
            self._metrics.queue_wait.record(started_at - queued_at, attributes)

            outcome = "ok"
            try:
                return context.run(fn, *args, **kwargs)
            except BaseException:
                outcome = "error"
                raise
            finally:
                duration = perf_counter() - started_at
                completed_attributes = {
                    **attributes,
                    "task.outcome": outcome,
                }
                self._metrics.task_duration.record(duration, completed_attributes)
                self._metrics.completed.add(1, completed_attributes)
                self._metrics.active.add(-1, attributes)

        try:
            return self._executor.submit(run)
        except BaseException:
            self._metrics.pending.add(-1, attributes)
            self._metrics.rejected.add(1, attributes)
            raise

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        self._executor.shutdown(wait=wait, cancel_futures=cancel_futures)

    def __enter__(self) -> InstrumentedExecutor:
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.shutdown()
