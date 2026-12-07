"""HTTP-метрики FastAPI для Prometheus."""
from time import perf_counter

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest

registry = CollectorRegistry()
validation_runs = Counter("diagram_validation_runs", "Diagram validation results", ("result",), registry=registry)
exports = Counter("diagram_exports", "Diagram export results", ("format", "result"), registry=registry)


def install_metrics(app: FastAPI) -> None:
    labels = ("method", "handler", "status")
    requests = Counter("http_requests", "HTTP requests", labels, registry=registry)
    duration = Histogram("http_request_duration_seconds", "HTTP response time", labels, registry=registry)

    @app.middleware("http")
    async def observe(request: Request, call_next):
        if request.url.path == "/metrics":
            return await call_next(request)
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            handler = getattr(route, "path", "unmatched")
            method = request.method if request.method in {"GET", "POST", "DELETE", "HEAD", "OPTIONS"} else "OTHER"
            requests.labels(method, handler, str(status)).inc()
            duration.labels(method, handler, str(status)).observe(perf_counter() - started)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(registry), headers={"Content-Type": CONTENT_TYPE_LATEST})
