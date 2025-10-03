# OpenTelemetry Collector Docker Image

Demo app for OpenTelemetry Collector.

## Build and push

```bash
docker buildx build \
  --platform linux/amd64 \
-t docker.io/busykoala/otel:latest .


docker push busykoala/otel:latest
```
