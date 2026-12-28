"""Local, in-memory OpenTelemetry. Export only the completed analysis to its evidence set."""

import json

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from intelligence import evaluate


def measured(data):
    exporter = InMemorySpanExporter()
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("release-intelligence")
    with tracer.start_as_current_span("release.assess") as root:
        root.set_attribute("inputs.revision", data["revision"])
        root.set_attribute("tests.count", len(data["tests"]))
        with tracer.start_as_current_span("evidence.evaluate"):
            report = evaluate(data, data["revision"])
        root.set_attribute("release.status", report["status"])
        root.set_attribute("findings.count", len(report["findings"]))
    spans = exporter.get_finished_spans()
    data["telemetry"] = {
        "id": format(root.get_span_context().trace_id, "032x"),
        "ms": round((spans[-1].end_time - spans[-1].start_time) / 1e6, 3),
    }
    result = json.dumps(
        [json.loads(span.to_json()) for span in spans], indent=2
    ).encode()
    provider.shutdown()
    return result
