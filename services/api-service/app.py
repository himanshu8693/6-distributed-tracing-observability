from flask import Flask, request, jsonify
import redis
import os
import time
import random
import logging
from datetime import datetime

# OpenTelemetry imports
from opentelemetry import trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
import requests

# Prometheus metrics
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

# Configure logging with trace correlation
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - [trace_id=%(otelTraceID)s span_id=%(otelSpanID)s] - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

# Prometheus metrics
REQUEST_COUNT = Counter('api_requests_total', 'Total API requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('api_request_duration_seconds', 'API request duration', ['method', 'endpoint'])

# Configure OpenTelemetry
def configure_tracing():
    # Create a resource to identify this service
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "api-service",
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
        ResourceAttributes.SERVICE_NAMESPACE: "distributed-tracing-demo"
    })
    
    # Set the tracer provider
    trace.set_tracer_provider(TracerProvider(resource=resource))
    
    # Create Jaeger exporter
    jaeger_exporter = JaegerExporter(
        agent_host_name=os.getenv("JAEGER_AGENT_HOST", "jaeger-agent"),
        agent_port=int(os.getenv("JAEGER_AGENT_PORT", "6831")),
    )
    
    # Create span processor and add exporter
    span_processor = BatchSpanProcessor(jaeger_exporter)
    trace.get_tracer_provider().add_span_processor(span_processor)
    
    # Auto-instrument Flask, Redis, and Requests
    FlaskInstrumentor().instrument_app(app)
    RedisInstrumentor().instrument()
    RequestsInstrumentor().instrument()

# Initialize tracing
configure_tracing()
tracer = trace.get_tracer(__name__)

# Redis connection with Vault secrets (simulated for now)
def get_redis_client():
    """Get Redis client with credentials from Vault"""
    # In production, these would come from Vault
    redis_host = os.getenv("REDIS_HOST", "redis")
    redis_port = int(os.getenv("REDIS_PORT", "6379"))
    redis_password = os.getenv("REDIS_PASSWORD", "")  # From Vault
    
    return redis.Redis(
        host=redis_host,
        port=redis_port,
        password=redis_password,
        decode_responses=True
    )

redis_client = get_redis_client()

# Custom middleware for trace correlation in logs
@app.before_request
def before_request():
    span = trace.get_current_span()
    if span:
        span_context = span.get_span_context()
        request.trace_id = f"{span_context.trace_id:032x}"
        request.span_id = f"{span_context.span_id:016x}"
    else:
        request.trace_id = "no-trace"
        request.span_id = "no-span"

@app.route('/health')
def health_check():
    """Health check endpoint for Consul"""
    with tracer.start_as_current_span("health_check") as span:
        span.set_attribute("health.status", "healthy")
        
        # Test Redis connection
        try:
            redis_client.ping()
            redis_status = "healthy"
        except Exception as e:
            logger.error(f"Redis health check failed: {e}")
            redis_status = "unhealthy"
            span.set_attribute("health.redis", "unhealthy")
            span.record_exception(e)
        
        span.set_attribute("health.redis", redis_status)
        
        return jsonify({
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "dependencies": {
                "redis": redis_status
            },
            "trace_id": getattr(request, 'trace_id', 'no-trace')
        })

@app.route('/api/data', methods=['GET'])
def get_data():
    """Get data from Redis with distributed tracing"""
    start_time = time.time()
    
    with tracer.start_as_current_span("get_data") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/api/data")
        
        try:
            # Add some artificial latency for demo purposes
            processing_time = random.uniform(0.1, 0.5)
            time.sleep(processing_time)
            span.set_attribute("processing.artificial_delay", processing_time)
            
            # Get data from Redis
            with tracer.start_as_current_span("redis_get") as redis_span:
                key = "demo:data"
                data = redis_client.get(key)
                redis_span.set_attribute("redis.key", key)
                
                if not data:
                    # Generate and store new data
                    with tracer.start_as_current_span("generate_data") as gen_span:
                        new_data = {
                            "id": random.randint(1, 1000),
                            "message": f"Generated at {datetime.utcnow().isoformat()}",
                            "random_value": random.uniform(1, 100)
                        }
                        
                        redis_client.setex(key, 300, str(new_data))  # 5 min TTL
                        data = str(new_data)
                        gen_span.set_attribute("data.generated", True)
                        gen_span.set_attribute("data.ttl", 300)
                
                redis_span.set_attribute("redis.hit", data is not None)
            
            # Log with trace correlation
            logger.info(f"Data retrieved successfully. Key: {key}")
            
            # Record metrics
            REQUEST_COUNT.labels(method='GET', endpoint='/api/data', status='200').inc()
            REQUEST_DURATION.labels(method='GET', endpoint='/api/data').observe(time.time() - start_time)
            
            span.set_attribute("response.data_length", len(data))
            span.set_attribute("http.status_code", 200)
            
            return jsonify({
                "success": True,
                "data": eval(data) if data else None,  # Simple eval for demo - use json.loads in production
                "trace_id": getattr(request, 'trace_id', 'no-trace'),
                "processing_time": processing_time
            })
            
        except Exception as e:
            logger.error(f"Error retrieving data: {e}")
            span.record_exception(e)
            span.set_attribute("error", True)
            span.set_attribute("http.status_code", 500)
            
            REQUEST_COUNT.labels(method='GET', endpoint='/api/data', status='500').inc()
            
            return jsonify({
                "success": False,
                "error": str(e),
                "trace_id": getattr(request, 'trace_id', 'no-trace')
            }), 500

@app.route('/api/data', methods=['POST'])
def create_data():
    """Create new data entry with tracing"""
    start_time = time.time()
    
    with tracer.start_as_current_span("create_data") as span:
        span.set_attribute("http.method", "POST")
        span.set_attribute("http.route", "/api/data")
        
        try:
            data = request.get_json()
            span.set_attribute("request.content_type", "application/json")
            span.set_attribute("request.data_size", len(str(data)))
            
            # Validate data
            with tracer.start_as_current_span("validate_data") as validate_span:
                if not data or 'message' not in data:
                    validate_span.set_attribute("validation.result", "failed")
                    validate_span.set_attribute("validation.error", "missing_message")
                    
                    REQUEST_COUNT.labels(method='POST', endpoint='/api/data', status='400').inc()
                    return jsonify({
                        "success": False,
                        "error": "Message field is required",
                        "trace_id": getattr(request, 'trace_id', 'no-trace')
                    }), 400
                
                validate_span.set_attribute("validation.result", "success")
            
            # Store in Redis
            with tracer.start_as_current_span("redis_store") as redis_span:
                key = f"demo:message:{random.randint(1, 10000)}"
                stored_data = {
                    "id": random.randint(1, 1000),
                    "message": data['message'],
                    "timestamp": datetime.utcnow().isoformat(),
                    "trace_id": getattr(request, 'trace_id', 'no-trace')
                }
                
                redis_client.setex(key, 3600, str(stored_data))  # 1 hour TTL
                redis_span.set_attribute("redis.key", key)
                redis_span.set_attribute("redis.ttl", 3600)
            
            # Make downstream call to demonstrate trace propagation
            with tracer.start_as_current_span("downstream_call") as downstream_span:
                try:
                    # Simulate call to another service
                    time.sleep(random.uniform(0.05, 0.2))
                    downstream_span.set_attribute("downstream.service", "external-api")
                    downstream_span.set_attribute("downstream.success", True)
                except Exception as e:
                    downstream_span.record_exception(e)
                    downstream_span.set_attribute("downstream.success", False)
            
            logger.info(f"Data created successfully. Key: {key}, Message: {data['message']}")
            
            REQUEST_COUNT.labels(method='POST', endpoint='/api/data', status='201').inc()
            REQUEST_DURATION.labels(method='POST', endpoint='/api/data').observe(time.time() - start_time)
            
            span.set_attribute("http.status_code", 201)
            span.set_attribute("data.created", True)
            
            return jsonify({
                "success": True,
                "data": stored_data,
                "key": key,
                "trace_id": getattr(request, 'trace_id', 'no-trace')
            }), 201
            
        except Exception as e:
            logger.error(f"Error creating data: {e}")
            span.record_exception(e)
            span.set_attribute("error", True)
            span.set_attribute("http.status_code", 500)
            
            REQUEST_COUNT.labels(method='POST', endpoint='/api/data', status='500').inc()
            
            return jsonify({
                "success": False,
                "error": str(e),
                "trace_id": getattr(request, 'trace_id', 'no-trace')
            }), 500

@app.route('/api/external')
def call_external_service():
    """Demonstrate trace propagation to external services"""
    with tracer.start_as_current_span("call_external_service") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/api/external")
        
        try:
            # Simulate external API call with trace propagation
            with tracer.start_as_current_span("external_api_call") as external_span:
                # In a real scenario, this would call another service
                # The trace context would be automatically propagated
                time.sleep(random.uniform(0.2, 0.8))
                
                external_span.set_attribute("external.service_name", "payment-service")
                external_span.set_attribute("external.endpoint", "/api/process")
                external_span.set_attribute("external.response_time", random.uniform(0.2, 0.8))
                
                # Simulate random success/failure
                if random.random() > 0.8:  # 20% failure rate
                    external_span.set_attribute("external.success", False)
                    external_span.set_attribute("error", True)
                    raise Exception("External service unavailable")
                
                external_span.set_attribute("external.success", True)
            
            logger.info("External service call completed successfully")
            
            return jsonify({
                "success": True,
                "external_response": "Payment processed successfully",
                "trace_id": getattr(request, 'trace_id', 'no-trace')
            })
            
        except Exception as e:
            logger.error(f"External service call failed: {e}")
            span.record_exception(e)
            span.set_attribute("error", True)
            
            return jsonify({
                "success": False,
                "error": "External service unavailable",
                "trace_id": getattr(request, 'trace_id', 'no-trace')
            }), 503

@app.route('/metrics')
def metrics():
    """Prometheus metrics endpoint"""
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}

@app.route('/')
def root():
    """Root endpoint with service information"""
    with tracer.start_as_current_span("root_endpoint") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/")
        
        return jsonify({
            "service": "api-service",
            "version": "1.0.0",
            "description": "API service with distributed tracing",
            "endpoints": [
                "/health",
                "/api/data",
                "/api/external",
                "/metrics"
            ],
            "trace_id": getattr(request, 'trace_id', 'no-trace')
        })

if __name__ == '__main__':
    logger.info("Starting API service with distributed tracing")
    app.run(host='0.0.0.0', port=5000, debug=False)