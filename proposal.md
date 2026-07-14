# SigNoz Article Proposal

Prepared: 2026-07-15 Asia/Shanghai

## Proposed Title

Detect Python Thread Pool Saturation with OpenTelemetry Metrics and SigNoz

## Reader Outcome

The reader will instrument a bounded Python `ThreadPoolExecutor`, send its
metrics through OpenTelemetry, and build a SigNoz view that distinguishes
worker-pool queue delay from task execution latency.

## Why This Is Useful

Automatic Python runtime metrics expose thread count but do not explain how
long application work waits for an available executor thread. A service can
therefore show rising request latency while task execution time remains stable.
The proposed tutorial gives readers an application-level saturation signal
without reading private executor internals.

## Outline

1. Reproduce saturation with a two-worker image-processing workload.
2. Explain why task duration alone hides queue delay.
3. Wrap `ThreadPoolExecutor.submit` with bounded OpenTelemetry attributes.
4. Record pending and active tasks with `UpDownCounter` instruments.
5. Record queue wait and execution time with separate histograms.
6. Preserve Python `contextvars` context in worker threads.
7. Export metrics to SigNoz over OTLP.
8. Compare P95 queue wait and task duration in Metrics Explorer.
9. Add an alert for sustained pending work and explain safe responses.
10. Test success, errors, rejection, and saturation without private APIs.

## Validation Plan

- A public repository will contain the complete runnable example and tests.
- The sample will run locally with a console exporter before any SigNoz setup.
- Screenshots will show the service metrics and a controlled saturation run.
- Package versions, commands, metric names, and dashboard steps will be checked
  against current SigNoz and OpenTelemetry documentation before delivery.

## Commercial and Workflow Questions

Before drafting the full article, please confirm the exact compensation for
this topic, the accepted payment method, and that editorial communication can
remain fully asynchronous through email and Notion comments.

The sample is self-initiated portfolio work. No production-customer results or
client relationship are implied.
