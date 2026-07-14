from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from instrumented_executor import InstrumentedExecutor  # noqa: E402


class RecordingInstrument:
    def __init__(self) -> None:
        self.events: list[tuple[float, dict[str, str]]] = []
        self._lock = threading.Lock()

    def add(self, value: float, attributes: dict[str, str]) -> None:
        self._append(value, attributes)

    def record(self, value: float, attributes: dict[str, str]) -> None:
        self._append(value, attributes)

    def _append(self, value: float, attributes: dict[str, str]) -> None:
        with self._lock:
            self.events.append((value, dict(attributes)))


class RecordingMeter:
    def __init__(self) -> None:
        self.instruments: dict[str, RecordingInstrument] = {}

    def create_counter(self, name: str, **_: Any) -> RecordingInstrument:
        return self._create(name)

    def create_up_down_counter(self, name: str, **_: Any) -> RecordingInstrument:
        return self._create(name)

    def create_histogram(self, name: str, **_: Any) -> RecordingInstrument:
        return self._create(name)

    def _create(self, name: str) -> RecordingInstrument:
        instrument = RecordingInstrument()
        self.instruments[name] = instrument
        return instrument


class InstrumentedExecutorTests(unittest.TestCase):
    def test_records_success_and_error_outcomes(self) -> None:
        meter = RecordingMeter()

        def fail() -> None:
            raise RuntimeError("expected failure")

        with InstrumentedExecutor(max_workers=2, meter=meter) as executor:
            success = executor.submit("demo-task", lambda: 42)
            failure = executor.submit("demo-task", fail)
            self.assertEqual(success.result(), 42)
            with self.assertRaisesRegex(RuntimeError, "expected failure"):
                failure.result()

        completed = meter.instruments["python.executor.tasks.completed"].events
        outcomes = sorted(event[1]["task.outcome"] for event in completed)
        self.assertEqual(outcomes, ["error", "ok"])
        self.assertEqual(
            sum(value for value, _ in meter.instruments["python.executor.tasks.pending"].events),
            0,
        )
        self.assertEqual(
            sum(value for value, _ in meter.instruments["python.executor.tasks.active"].events),
            0,
        )

    def test_queue_wait_exposes_worker_saturation(self) -> None:
        meter = RecordingMeter()
        first_started = threading.Event()
        release_first = threading.Event()

        def blocking_task() -> str:
            first_started.set()
            release_first.wait(timeout=2)
            return "first"

        with InstrumentedExecutor(max_workers=1, meter=meter) as executor:
            first = executor.submit("demo-task", blocking_task)
            self.assertTrue(first_started.wait(timeout=1))
            second = executor.submit("demo-task", lambda: "second")
            time.sleep(0.05)
            release_first.set()
            self.assertEqual(first.result(timeout=1), "first")
            self.assertEqual(second.result(timeout=1), "second")

        waits = [
            value
            for value, _ in meter.instruments["python.executor.queue.wait"].events
        ]
        self.assertEqual(len(waits), 2)
        self.assertGreater(max(waits), 0.04)

    def test_rejected_submission_balances_pending_count(self) -> None:
        meter = RecordingMeter()
        executor = InstrumentedExecutor(max_workers=1, meter=meter)
        executor.shutdown()

        with self.assertRaises(RuntimeError):
            executor.submit("demo-task", lambda: None)

        rejected = meter.instruments["python.executor.tasks.rejected"].events
        self.assertEqual(len(rejected), 1)
        self.assertEqual(
            sum(value for value, _ in meter.instruments["python.executor.tasks.pending"].events),
            0,
        )


if __name__ == "__main__":
    unittest.main()
