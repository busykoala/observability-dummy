import logging
import os
from fastapi import FastAPI
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST, REGISTRY
from starlette.responses import Response

# ---- OpenTelemetry setup ----
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor

service_name = os.getenv("OTEL_SERVICE_NAME", os.getenv("SERVICE_NAME", "demo-app"))
resource = Resource.create({
    "service.name": service_name,
    "service.namespace": "demo",
    "deployment.environment": os.getenv("ENV", "dev"),
})

provider = TracerProvider(resource=resource)
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)

# Correlate logs with current trace/span
LoggingInstrumentor().instrument(set_logging_format=True)

app = FastAPI(title="Demo Observability App")

# >>> THIS is the important line: it adds ASGI middleware that
# extracts incoming trace headers from ingress-nginx and starts a SERVER span
FastAPIInstrumentor.instrument_app(app, excluded_urls="^/metrics($|/)")

REQS = Counter("demo_requests_total", "Number of demo requests", ["route"])

@app.get("/metrics")
def metrics():
    data = generate_latest(REGISTRY)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)

@app.get("/hello")
def hello():
    # This child span will now sit under the FastAPI SERVER span,
    # which itself is a child of the ingress-nginx span.
    with tracer.start_as_current_span("hello-handler"):
        REQS.labels(route="/hello").inc()
        current_span = trace.get_current_span()
        span_ctx = current_span.get_span_context()
        trace_id = format(span_ctx.trace_id, "032x")
        logging.getLogger("app").info(f"hello called trace_id={trace_id}")
        return {"message": "hi from demo", "trace_id": trace_id}
