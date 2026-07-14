# Detect Python Thread Pool Saturation with OpenTelemetry

A runnable proof for separating queue delay from task execution time in a
`ThreadPoolExecutor`. The wrapper exports stable OpenTelemetry metrics that can
be viewed in SigNoz or any OpenTelemetry Protocol (OTLP) backend.

## Why This Signal Matters

Request latency can rise even when every individual task runs at its normal
speed. If a fixed-size worker pool is saturated, tasks spend time waiting for a
worker before execution starts. A duration metric around the task body misses
that delay and points the investigation at the wrong code.

This sample records both phases:

```mermaid
flowchart LR
    A[Submit task] --> B[Pending queue]
    B -->|queue wait| C[Worker starts]
    C -->|task duration| D[Success or error]
```

## Metrics

| Metric | Type | Use |
| --- | --- | --- |
| `python.executor.tasks.submitted` | Counter | Submitted workload volume |
| `python.executor.tasks.completed` | Counter | Completion rate by outcome |
| `python.executor.tasks.rejected` | Counter | Submissions made after shutdown or rejection |
| `python.executor.tasks.pending` | UpDownCounter | Current work waiting for a thread |
| `python.executor.tasks.active` | UpDownCounter | Current work executing |
| `python.executor.queue.wait` | Histogram | Time from submit to worker start |
| `python.executor.task.duration` | Histogram | Time spent inside the task body |

The `task.name` attribute must be a stable operation name such as
`resize-image`. Do not use request IDs, user IDs, URLs, or other unbounded
values because they create high-cardinality telemetry.

## Run the Tests

The tests use a thread-safe recording meter, so they do not need OpenTelemetry
packages or a running backend.

```console
python -m unittest discover -s tests -v
```

The saturation test starts one worker, blocks the first task, and verifies that
the second task reports measurable queue wait.

## Run with the Console Exporter

Create an environment and install the OpenTelemetry packages.

```console
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python src\demo.py
```

The demo submits twelve image-resize jobs to two workers. Ten complete and two
raise an expected error. The console exporter prints one-second metric batches.

## Send Metrics to SigNoz Cloud

Set the metrics endpoint and ingestion header shown in the SigNoz Cloud
ingestion settings, then run the same demo.

```powershell
$env:OTEL_EXPORTER_OTLP_METRICS_ENDPOINT = "https://ingest.<region>.signoz.cloud:443/v1/metrics"
$env:OTEL_EXPORTER_OTLP_HEADERS = "signoz-ingestion-key=<key>"
.venv\Scripts\python src\demo.py
```

In Metrics Explorer, compare the P95 values of
`python.executor.queue.wait` and `python.executor.task.duration`. Rising queue
wait with stable task duration indicates worker saturation. Pair that view with
`python.executor.tasks.pending` and `python.executor.tasks.active` to decide
whether to reduce arrival rate, increase worker capacity, or move the workload
to a durable queue.

## Design Notes

- The wrapper records a task as pending before handing it to the executor, then
  balances the pending count if the executor rejects the submission.
- The caller's `contextvars` context is copied into the worker thread so trace
  context and request-scoped values can propagate safely.
- Success and failure share the same duration metric and differ through the
  bounded `task.outcome` attribute.
- Tests verify success, error, saturation, and rejection behavior without
  relying on private `ThreadPoolExecutor` internals.

This is self-initiated portfolio work, not a claim about a production customer
deployment.
