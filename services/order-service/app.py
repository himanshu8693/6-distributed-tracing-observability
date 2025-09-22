"""
Order Service - Microservice for processing orders with distributed tracing
Integrates with API service and payment service
"""

import os
import json
import uuid
import time
import random
import logging
from datetime import datetime
from typing import Dict, Any, Optional

import redis
from flask import Flask, request, jsonify
from opentelemetry import trace, metrics
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.propagate import set_global_textmap
import requests

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - [trace_id=%(otelTraceID)s span_id=%(otelSpanID)s] - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

# Configure OpenTelemetry
def configure_tracing():
    """Configure OpenTelemetry tracing for the order service"""
    
    # Set up tracer provider
    tracer_provider = TracerProvider()
    trace.set_tracer_provider(tracer_provider)
    
    # Configure Jaeger exporter
    jaeger_exporter = JaegerExporter(
        agent_host_name=os.getenv("OTEL_EXPORTER_JAEGER_AGENT_HOST", "localhost"),
        agent_port=int(os.getenv("OTEL_EXPORTER_JAEGER_AGENT_PORT", "6831")),
    )
    
    # Add span processor
    span_processor = BatchSpanProcessor(jaeger_exporter)
    tracer_provider.add_span_processor(span_processor)
    
    # Set up metrics
    prometheus_reader = PrometheusMetricReader()
    metrics_provider = MeterProvider(metric_readers=[prometheus_reader])
    metrics.set_meter_provider(metrics_provider)
    
    # Set propagator
    set_global_textmap(TraceContextTextMapPropagator())

# Configure tracing
configure_tracing()

# Initialize instrumentation
FlaskInstrumentor().instrument_app(app)
RedisInstrumentor().instrument()
RequestsInstrumentor().instrument()

# Get tracer and meter
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)

# Create metrics
order_counter = meter.create_counter(
    "orders_total",
    description="Total number of orders processed"
)

order_value_histogram = meter.create_histogram(
    "order_value_amount",
    description="Order value distribution"
)

order_processing_time = meter.create_histogram(
    "order_processing_duration_seconds",
    description="Order processing time in seconds"
)

order_status_counter = meter.create_counter(
    "order_status_total",
    description="Order status counts",
    unit="1"
)

# Redis connection
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD", ""),
    decode_responses=True
)

# Order service configuration
PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL", "http://payment-service:5002")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://inventory-service:5003")

class OrderProcessor:
    """Order processing business logic with distributed tracing"""
    
    def __init__(self):
        self.tracer = tracer
        
    def validate_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate order data with custom spans"""
        with self.tracer.start_as_current_span("order.validate") as span:
            span.set_attribute("order.id", order_data.get("order_id"))
            span.set_attribute("order.items_count", len(order_data.get("items", [])))
            
            # Simulate validation logic
            if not order_data.get("customer_id"):
                span.set_attribute("validation.error", "missing_customer_id")
                span.record_exception(ValueError("Customer ID is required"))
                raise ValueError("Customer ID is required")
            
            if not order_data.get("items"):
                span.set_attribute("validation.error", "no_items")
                span.record_exception(ValueError("Order must contain items"))
                raise ValueError("Order must contain items")
            
            total_amount = sum(item.get("price", 0) * item.get("quantity", 1) 
                             for item in order_data.get("items", []))
            
            span.set_attribute("order.total_amount", total_amount)
            span.set_attribute("validation.status", "success")
            
            logger.info(f"Order validated successfully: {order_data.get('order_id')}")
            
            return {
                "valid": True,
                "total_amount": total_amount,
                "validated_at": datetime.utcnow().isoformat()
            }
    
    def check_inventory(self, items: list) -> Dict[str, Any]:
        """Check inventory availability with external service call"""
        with self.tracer.start_as_current_span("order.check_inventory") as span:
            span.set_attribute("inventory.items_count", len(items))
            
            try:
                # Prepare inventory check request
                inventory_request = {
                    "items": items,
                    "check_id": str(uuid.uuid4())
                }
                
                span.set_attribute("inventory.check_id", inventory_request["check_id"])
                
                # Simulate inventory service call
                # In real implementation, this would call the inventory service
                inventory_response = self._simulate_inventory_check(items)
                
                span.set_attribute("inventory.available", inventory_response["available"])
                span.set_attribute("inventory.response_time", inventory_response.get("response_time", 0))
                
                logger.info(f"Inventory check completed: {inventory_response}")
                
                return inventory_response
                
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("inventory.error", str(e))
                logger.error(f"Inventory check failed: {e}")
                raise
    
    def _simulate_inventory_check(self, items: list) -> Dict[str, Any]:
        """Simulate inventory service response"""
        # Simulate network delay
        time.sleep(random.uniform(0.1, 0.3))
        
        # Simulate 10% inventory shortage
        available = random.random() > 0.1
        
        return {
            "available": available,
            "checked_items": len(items),
            "response_time": random.uniform(0.1, 0.3),
            "timestamp": datetime.utcnow().isoformat()
        }
    
    def process_payment(self, order_data: Dict[str, Any], amount: float) -> Dict[str, Any]:
        """Process payment with payment service"""
        with self.tracer.start_as_current_span("order.process_payment") as span:
            span.set_attribute("payment.amount", amount)
            span.set_attribute("payment.currency", "USD")
            span.set_attribute("payment.customer_id", order_data.get("customer_id"))
            
            try:
                payment_request = {
                    "order_id": order_data.get("order_id"),
                    "customer_id": order_data.get("customer_id"),
                    "amount": amount,
                    "currency": "USD",
                    "payment_method": order_data.get("payment_method", "credit_card")
                }
                
                # Add tracing headers for downstream service
                headers = {}
                TraceContextTextMapPropagator().inject(headers)
                
                # Call payment service
                response = requests.post(
                    f"{PAYMENT_SERVICE_URL}/process",
                    json=payment_request,
                    headers=headers,
                    timeout=30
                )
                
                response.raise_for_status()
                payment_result = response.json()
                
                span.set_attribute("payment.transaction_id", payment_result.get("transaction_id"))
                span.set_attribute("payment.status", payment_result.get("status"))
                
                logger.info(f"Payment processed: {payment_result}")
                
                return payment_result
                
            except requests.exceptions.RequestException as e:
                span.record_exception(e)
                span.set_attribute("payment.error", str(e))
                logger.error(f"Payment processing failed: {e}")
                raise
    
    def save_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save order to Redis with expiration"""
        with self.tracer.start_as_current_span("order.save") as span:
            order_id = order_data.get("order_id")
            span.set_attribute("order.id", order_id)
            
            try:
                # Prepare order for storage
                order_record = {
                    **order_data,
                    "created_at": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "processing_node": os.getenv("HOSTNAME", "unknown")
                }
                
                # Save to Redis with 24 hour expiration
                redis_key = f"order:{order_id}"
                redis_client.setex(
                    redis_key,
                    86400,  # 24 hours
                    json.dumps(order_record)
                )
                
                span.set_attribute("order.storage_key", redis_key)
                span.set_attribute("order.ttl", 86400)
                
                logger.info(f"Order saved: {order_id}")
                
                return order_record
                
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("order.save_error", str(e))
                logger.error(f"Failed to save order: {e}")
                raise

# Initialize order processor
order_processor = OrderProcessor()

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "order-service",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    })

@app.route("/metrics", methods=["GET"])
def metrics():
    """Prometheus metrics endpoint"""
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}

@app.route("/process", methods=["POST"])
def process_order():
    """Process a new order with full distributed tracing"""
    start_time = time.time()
    
    with tracer.start_as_current_span("order.process_request") as span:
        try:
            # Get request data
            order_data = request.get_json()
            if not order_data:
                raise ValueError("No order data provided")
            
            # Generate order ID if not provided
            if not order_data.get("order_id"):
                order_data["order_id"] = f"order-{uuid.uuid4()}"
            
            order_id = order_data["order_id"]
            span.set_attribute("order.id", order_id)
            span.set_attribute("order.customer_id", order_data.get("customer_id"))
            
            logger.info(f"Processing order: {order_id}")
            
            # Step 1: Validate order
            validation_result = order_processor.validate_order(order_data)
            total_amount = validation_result["total_amount"]
            
            # Step 2: Check inventory
            inventory_result = order_processor.check_inventory(order_data.get("items", []))
            if not inventory_result["available"]:
                raise ValueError("Insufficient inventory")
            
            # Step 3: Process payment
            payment_result = order_processor.process_payment(order_data, total_amount)
            if payment_result.get("status") != "approved":
                raise ValueError("Payment failed")
            
            # Step 4: Save order
            order_data.update({
                "total_amount": total_amount,
                "payment_transaction_id": payment_result.get("transaction_id"),
                "inventory_check_id": inventory_result.get("check_id")
            })
            
            final_order = order_processor.save_order(order_data)
            
            # Record metrics
            processing_time = time.time() - start_time
            order_counter.add(1, {"status": "success", "customer_id": order_data.get("customer_id")})
            order_value_histogram.record(total_amount, {"currency": "USD"})
            order_processing_time.record(processing_time)
            order_status_counter.add(1, {"status": "completed"})
            
            span.set_attribute("order.processing_time", processing_time)
            span.set_attribute("order.status", "completed")
            
            logger.info(f"Order processed successfully: {order_id} in {processing_time:.2f}s")
            
            return jsonify({
                "success": True,
                "order_id": order_id,
                "status": "completed",
                "total_amount": total_amount,
                "processing_time": processing_time,
                "payment_transaction_id": payment_result.get("transaction_id")
            }), 201
            
        except ValueError as e:
            # Record failure metrics
            processing_time = time.time() - start_time
            order_counter.add(1, {"status": "failed"})
            order_status_counter.add(1, {"status": "failed"})
            order_processing_time.record(processing_time)
            
            span.record_exception(e)
            span.set_attribute("order.error", str(e))
            span.set_attribute("order.status", "failed")
            
            logger.error(f"Order validation failed: {e}")
            
            return jsonify({
                "success": False,
                "error": str(e),
                "error_type": "validation_error"
            }), 400
            
        except Exception as e:
            # Record error metrics
            processing_time = time.time() - start_time
            order_counter.add(1, {"status": "error"})
            order_status_counter.add(1, {"status": "error"})
            order_processing_time.record(processing_time)
            
            span.record_exception(e)
            span.set_attribute("order.error", str(e))
            span.set_attribute("order.status", "error")
            
            logger.error(f"Order processing failed: {e}")
            
            return jsonify({
                "success": False,
                "error": "Internal server error",
                "error_type": "processing_error"
            }), 500

@app.route("/status/<order_id>", methods=["GET"])
def get_order_status(order_id):
    """Get order status by ID"""
    with tracer.start_as_current_span("order.get_status") as span:
        span.set_attribute("order.id", order_id)
        
        try:
            # Retrieve from Redis
            redis_key = f"order:{order_id}"
            order_data = redis_client.get(redis_key)
            
            if not order_data:
                span.set_attribute("order.found", False)
                return jsonify({
                    "success": False,
                    "error": "Order not found"
                }), 404
            
            order_record = json.loads(order_data)
            span.set_attribute("order.found", True)
            span.set_attribute("order.status", order_record.get("status"))
            
            return jsonify({
                "success": True,
                "order": order_record
            })
            
        except Exception as e:
            span.record_exception(e)
            logger.error(f"Failed to retrieve order {order_id}: {e}")
            
            return jsonify({
                "success": False,
                "error": "Failed to retrieve order"
            }), 500

@app.route("/orders", methods=["GET"])
def list_orders():
    """List recent orders"""
    with tracer.start_as_current_span("order.list") as span:
        try:
            # Get order keys from Redis
            order_keys = redis_client.keys("order:*")
            span.set_attribute("orders.count", len(order_keys))
            
            orders = []
            for key in order_keys[:50]:  # Limit to 50 most recent
                order_data = redis_client.get(key)
                if order_data:
                    orders.append(json.loads(order_data))
            
            # Sort by creation time
            orders.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            
            return jsonify({
                "success": True,
                "orders": orders,
                "total_count": len(orders)
            })
            
        except Exception as e:
            span.record_exception(e)
            logger.error(f"Failed to list orders: {e}")
            
            return jsonify({
                "success": False,
                "error": "Failed to retrieve orders"
            }), 500

if __name__ == "__main__":
    # Start the application
    logger.info("Starting Order Service with OpenTelemetry tracing")
    app.run(host="0.0.0.0", port=5001, debug=False)