# Distributed Tracing Guide

This guide explains how to implement, configure, and use distributed tracing with OpenTelemetry, Jaeger, and Zipkin in our microservices architecture.

## Overview

Distributed tracing helps you understand the flow of requests through your microservices architecture by tracking requests across service boundaries. This is essential for:

- **Performance Analysis**: Identify bottlenecks and slow services
- **Error Debugging**: Trace errors across service boundaries
- **Dependency Mapping**: Understand service interactions
- **SLA Monitoring**: Measure end-to-end request latency

## Architecture

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Frontend  │───▶│ API Service │───▶│    Redis    │
│   Service   │    │             │    │             │
└─────────────┘    └─────────────┘    └─────────────┘
       │                   │                   │
       │                   │                   │
       ▼                   ▼                   ▼
┌─────────────────────────────────────────────────────┐
│           OpenTelemetry Auto-Instrumentation        │
│              (Trace Context Propagation)            │
└─────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────┐
│                 Jaeger Collector                    │
│              (Trace Aggregation)                    │
└─────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────┐
│                 Elasticsearch                       │
│              (Trace Storage)                        │
└─────────────────────────────────────────────────────┘
```

## Implementation

### 1. Service Instrumentation

Our services use OpenTelemetry for automatic instrumentation:

#### API Service (`services/api-service/app.py`)

```python
from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor

# Configure tracing
trace.set_tracer_provider(TracerProvider())
tracer = trace.get_tracer(__name__)

# Configure Jaeger exporter
jaeger_exporter = JaegerExporter(
    agent_host_name="jaeger",
    agent_port=6831,
)

span_processor = BatchSpanProcessor(jaeger_exporter)
trace.get_tracer_provider().add_span_processor(span_processor)

# Auto-instrument Flask, Redis, and HTTP requests
FlaskInstrumentor().instrument_app(app)
RedisInstrumentor().instrument()
RequestsInstrumentor().instrument()

@app.route('/api/data')
def get_data():
    # Create custom span for business logic
    with tracer.start_as_current_span("get_data_logic") as span:
        span.set_attribute("user.id", request.headers.get('user-id', 'anonymous'))
        span.set_attribute("data.type", "user_data")
        
        # Simulate business logic
        data = fetch_from_redis()
        process_data(data)
        
        span.set_attribute("data.size", len(data))
        return jsonify(data)

def fetch_from_redis():
    # This will be automatically traced by RedisInstrumentor
    return redis_client.get('user_data')

def process_data(data):
    # Create nested span for data processing
    with tracer.start_as_current_span("process_data") as span:
        span.set_attribute("processing.algorithm", "v2")
        # Processing logic here
        time.sleep(0.1)  # Simulate processing time
        span.add_event("data_processed", {"records": len(data)})
        return data
```

#### Frontend Service (`services/frontend-service/app.py`)

```python
from opentelemetry import trace
from opentelemetry.propagate import inject

tracer = trace.get_tracer(__name__)

@app.route('/')
def index():
    with tracer.start_as_current_span("frontend_request") as span:
        span.set_attribute("page", "index")
        span.set_attribute("user.session", session.get('session_id'))
        
        # Prepare headers for context propagation
        headers = {}
        inject(headers)
        
        # Call API service with trace context
        response = requests.get(
            'http://api-service:5000/api/data',
            headers=headers
        )
        
        span.set_attribute("api.response.status", response.status_code)
        span.set_attribute("api.response.size", len(response.content))
        
        if response.status_code != 200:
            span.record_exception(Exception(f"API call failed: {response.status_code}"))
            span.set_status(Status(StatusCode.ERROR, "API call failed"))
        
        return render_template('index.html', data=response.json())
```

### 2. Configuration

#### Environment Variables

Set these environment variables in your Kubernetes deployments:

```bash
# Jaeger configuration
JAEGER_AGENT_HOST=jaeger
JAEGER_AGENT_PORT=6831
OTEL_EXPORTER_JAEGER_ENDPOINT=http://jaeger:14268/api/traces

# Service identification
OTEL_SERVICE_NAME=api-service
OTEL_SERVICE_VERSION=1.0.0
OTEL_RESOURCE_ATTRIBUTES=service.name=api-service,service.version=1.0.0,environment=production

# Sampling configuration
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=1.0  # 100% sampling for development
```

#### Kubernetes Annotations

Add these annotations to your Kubernetes deployments:

```yaml
annotations:
  # Jaeger injection
  sidecar.jaegertracing.io/inject: "true"
  
  # OpenTelemetry configuration
  instrumentation.opentelemetry.io/inject-python: "true"
  
  # Sampling configuration
  instrumentation.opentelemetry.io/otel-traces-sampler: "parentbased_traceidratio"
  instrumentation.opentelemetry.io/otel-traces-sampler-arg: "1.0"
```

### 3. Custom Spans and Attributes

#### Creating Custom Spans

```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

def complex_business_logic(user_id):
    with tracer.start_as_current_span("business_logic") as span:
        # Add attributes
        span.set_attribute("user.id", user_id)
        span.set_attribute("operation.type", "data_processing")
        
        # Add events
        span.add_event("processing_started", {"timestamp": time.time()})
        
        try:
            result = process_user_data(user_id)
            span.set_attribute("result.size", len(result))
            span.add_event("processing_completed", {"records": len(result)})
            return result
        except Exception as e:
            # Record exceptions
            span.record_exception(e)
            span.set_status(Status(StatusCode.ERROR, str(e)))
            raise
```

#### Baggage for Cross-Service Context

```python
from opentelemetry import baggage

# Set baggage in the frontend service
with baggage.set_baggage("user.tier", "premium"):
    response = requests.get('http://api-service:5000/api/data')

# Access baggage in the API service
def get_data():
    user_tier = baggage.get_baggage("user.tier", "standard")
    
    with tracer.start_as_current_span("get_data") as span:
        span.set_attribute("user.tier", user_tier)
        
        if user_tier == "premium":
            return get_premium_data()
        else:
            return get_standard_data()
```

## Trace Analysis

### 1. Jaeger UI

Access Jaeger UI at `http://jaeger.yourdomain.com` to:

1. **Find Traces**: Search by service, operation, tags, or time range
2. **Analyze Performance**: View trace timeline and identify bottlenecks
3. **Debug Errors**: Find traces with errors and examine error details
4. **Service Dependencies**: View service dependency graph

#### Common Queries

```
# Find slow requests
duration > 1s

# Find errors
error=true

# Find traces for specific user
user.id=12345

# Find traces with specific attributes
http.status_code=500
```

### 2. Grafana Integration

Create Grafana dashboards for trace metrics:

```json
{
  "targets": [
    {
      "expr": "histogram_quantile(0.95, rate(traces_duration_seconds_bucket[5m]))",
      "legendFormat": "95th percentile latency"
    },
    {
      "expr": "rate(traces_total[5m])",
      "legendFormat": "Request rate"
    },
    {
      "expr": "rate(traces_errors_total[5m]) / rate(traces_total[5m])",
      "legendFormat": "Error rate"
    }
  ]
}
```

### 3. Alerting on Trace Metrics

Configure Prometheus alerts:

```yaml
groups:
  - name: tracing_alerts
    rules:
      - alert: HighTraceLatency
        expr: histogram_quantile(0.95, rate(traces_duration_seconds_bucket[5m])) > 2
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High trace latency detected"
          description: "95th percentile latency is {{ $value }}s"

      - alert: HighTraceErrorRate
        expr: rate(traces_errors_total[5m]) / rate(traces_total[5m]) > 0.05
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "High trace error rate"
          description: "Error rate is {{ $value | humanizePercentage }}"
```

## Best Practices

### 1. Span Naming

```python
# Good: Descriptive, hierarchical names
with tracer.start_as_current_span("user_service.get_profile"):
    pass

with tracer.start_as_current_span("database.query.user_by_id"):
    pass

# Bad: Generic or uninformative names
with tracer.start_as_current_span("method1"):
    pass
```

### 2. Attribute Guidelines

```python
# Use semantic conventions
span.set_attribute("http.method", "GET")
span.set_attribute("http.url", "https://api.example.com/users/123")
span.set_attribute("http.status_code", 200)

# Add business context
span.set_attribute("user.id", user_id)
span.set_attribute("tenant.id", tenant_id)
span.set_attribute("operation.type", "data_export")

# Avoid high-cardinality attributes
# Bad: span.set_attribute("request.timestamp", timestamp)
# Good: span.add_event("request_received", {"timestamp": timestamp})
```

### 3. Sampling Strategies

```python
# Production: Use head-based sampling
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.1  # 10% sampling

# Development: Sample everything
OTEL_TRACES_SAMPLER=always_on

# Custom sampling based on business logic
class CustomSampler(Sampler):
    def should_sample(self, context, trace_id, name, kind, attributes, links, trace_state):
        # Sample 100% of error traces
        if attributes.get("error") == "true":
            return SamplingResult(SamplingDecision.RECORD_AND_SAMPLE)
        
        # Sample 10% of normal traces
        if trace_id % 10 == 0:
            return SamplingResult(SamplingDecision.RECORD_AND_SAMPLE)
        
        return SamplingResult(SamplingDecision.NOT_RECORD)
```

### 4. Performance Considerations

```python
# Use batch span processor for better performance
from opentelemetry.sdk.trace.export import BatchSpanProcessor

span_processor = BatchSpanProcessor(
    jaeger_exporter,
    max_queue_size=2048,
    schedule_delay_millis=5000,
    max_export_batch_size=512,
)

# Avoid creating spans in tight loops
# Bad:
for item in large_list:
    with tracer.start_as_current_span(f"process_item_{item.id}"):
        process(item)

# Good:
with tracer.start_as_current_span("process_batch") as span:
    span.set_attribute("batch.size", len(large_list))
    for item in large_list:
        process(item)
```

## Troubleshooting

### Common Issues

1. **Traces Not Appearing**: Check Jaeger agent connectivity and service configuration
2. **Missing Context Propagation**: Ensure headers are properly injected and extracted
3. **High Memory Usage**: Adjust batch processor settings and sampling rates
4. **Performance Impact**: Monitor span creation overhead and optimize hot paths

### Debug Commands

```bash
# Check Jaeger collector logs
kubectl logs -l app=jaeger-collector

# Verify trace data in Elasticsearch
kubectl exec elasticsearch-0 -- curl "localhost:9200/jaeger-*/_search?pretty"

# Test trace propagation
kubectl exec -it api-service-pod -- curl -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01" localhost:5000/api/data

# Monitor span processor metrics
kubectl port-forward prometheus-0 9090:9090
# Open http://localhost:9090 and query: otel_batch_span_processor_*
```

## Advanced Topics

### 1. Correlation with Logs

Configure structured logging to include trace context:

```python
import logging
from opentelemetry import trace

# Configure logging format
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - [trace_id=%(trace_id)s span_id=%(span_id)s] - %(message)s'
)

class TraceFormatter(logging.Formatter):
    def format(self, record):
        span = trace.get_current_span()
        if span:
            record.trace_id = format(span.get_span_context().trace_id, '032x')
            record.span_id = format(span.get_span_context().span_id, '016x')
        else:
            record.trace_id = '0' * 32
            record.span_id = '0' * 16
        return super().format(record)
```

### 2. Custom Metrics from Traces

Extract metrics from trace data:

```python
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader

# Create custom metrics based on spans
meter = metrics.get_meter(__name__)

request_duration = meter.create_histogram(
    "request_duration_seconds",
    description="Request duration in seconds",
    unit="s"
)

request_count = meter.create_counter(
    "requests_total",
    description="Total number of requests"
)

# In your span completion handler
def on_span_end(span):
    duration = (span.end_time - span.start_time) / 1e9  # Convert to seconds
    
    request_duration.record(
        duration,
        attributes={
            "service": span.resource.attributes.get("service.name"),
            "operation": span.name,
            "status": span.status.status_code.name
        }
    )
    
    request_count.add(
        1,
        attributes={
            "service": span.resource.attributes.get("service.name"),
            "operation": span.name
        }
    )
```

### 3. Trace-based Testing

Use traces for integration testing:

```python
import time
from opentelemetry.test_utils import TestCase

class TraceTestCase(TestCase):
    def test_user_journey(self):
        # Generate test traffic
        response = self.client.get('/api/users/123')
        
        # Wait for traces to be exported
        time.sleep(2)
        
        # Query traces from Jaeger
        traces = self.get_traces_for_service("api-service")
        
        # Assertions
        self.assertEqual(len(traces), 1)
        self.assertLess(traces[0].duration, 1000)  # Less than 1 second
        self.assertEqual(traces[0].status, "OK")
        
        # Check for expected spans
        span_names = [span.operation_name for span in traces[0].spans]
        self.assertIn("database.query.user_by_id", span_names)
        self.assertIn("cache.get", span_names)
```

For more troubleshooting information, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).