from __future__ import annotations

import os
import random
import time

from opentelemetry import metrics
from opentelemetry.exporter.otlp.proto.http.metric_exporter import (
    OTLPMetricExporter,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.resources import Resource

from instrumented_executor import InstrumentedExecutor


def build_provider() -> MeterProvider:
    if os.getenv("OTEL_EXPORTER_OTLP_METRICS_ENDPOINT"):
        exporter = OTLPMetricExporter()
    else:
        exporter = ConsoleMetricExporter()

    reader = PeriodicExportingMetricReader(
        exporter,
        export_interval_millis=1_000,
    )
    provider = MeterProvider(
        resource=Resource.create(
            {
                "service.name": "python-threadpool-demo",
                "deployment.environment.name": "local",
            }
        ),
        metric_readers=[reader],
    )
    metrics.set_meter_provider(provider)
    return provider


def resize_image(image_id: int) -> str:
    time.sleep(random.uniform(0.15, 0.45))
    if image_id in {5, 10}:
        raise ValueError(f"image {image_id} is corrupt")
    return f"image-{image_id}.webp"


def main() -> None:
    provider = build_provider()
    meter = metrics.get_meter("threadpool-demo", "1.0.0")

    futures = []
    with InstrumentedExecutor(max_workers=2, meter=meter) as executor:
        for image_id in range(1, 13):
            futures.append(executor.submit("resize-image", resize_image, image_id))

        for future in futures:
            try:
                print(future.result())
            except ValueError as error:
                print(f"failed: {error}")

    provider.force_flush()
    provider.shutdown()


if __name__ == "__main__":
    main()
