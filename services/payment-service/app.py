"""
Payment Service - Microservice for processing payments with distributed tracing
Handles payment processing with various payment methods and fraud detection
"""

import os
import json
import uuid
import time
import random
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from decimal import Decimal

import redis
from flask import Flask, request, jsonify
from opentelemetry import trace, metrics
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.propagate import set_global_textmap

# Configure logging with trace correlation
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - [trace_id=%(otelTraceID)s span_id=%(otelSpanID)s] - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)

# Configure OpenTelemetry
def configure_tracing():
    """Configure OpenTelemetry tracing for the payment service"""
    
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

# Get tracer and meter
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)

# Create metrics
payment_counter = meter.create_counter(
    "payments_total",
    description="Total number of payment attempts"
)

payment_amount_histogram = meter.create_histogram(
    "payment_amount_value",
    description="Payment amount distribution"
)

payment_processing_time = meter.create_histogram(
    "payment_processing_duration_seconds",
    description="Payment processing time in seconds"
)

payment_status_counter = meter.create_counter(
    "payment_status_total",
    description="Payment status counts"
)

fraud_detection_counter = meter.create_counter(
    "fraud_detection_total",
    description="Fraud detection results"
)

# Redis connection for caching payment data
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD", ""),
    decode_responses=True
)

# Payment processor configuration
FRAUD_DETECTION_ENABLED = os.getenv("FRAUD_DETECTION_ENABLED", "true").lower() == "true"
MAX_PAYMENT_AMOUNT = float(os.getenv("MAX_PAYMENT_AMOUNT", "10000.0"))
PAYMENT_GATEWAY_TIMEOUT = int(os.getenv("PAYMENT_GATEWAY_TIMEOUT", "30"))

class PaymentProcessor:
    """Payment processing business logic with distributed tracing"""
    
    def __init__(self):
        self.tracer = tracer
        
    def validate_payment_request(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate payment request data"""
        with self.tracer.start_as_current_span("payment.validate_request") as span:
            span.set_attribute("payment.order_id", payment_data.get("order_id"))
            span.set_attribute("payment.amount", payment_data.get("amount", 0))
            span.set_attribute("payment.currency", payment_data.get("currency", "USD"))
            span.set_attribute("payment.method", payment_data.get("payment_method", "unknown"))
            
            errors = []
            
            # Validate required fields
            if not payment_data.get("order_id"):
                errors.append("Order ID is required")
            
            if not payment_data.get("customer_id"):
                errors.append("Customer ID is required")
            
            if not payment_data.get("amount"):
                errors.append("Payment amount is required")
            
            amount = payment_data.get("amount", 0)
            if amount <= 0:
                errors.append("Payment amount must be positive")
            
            if amount > MAX_PAYMENT_AMOUNT:
                errors.append(f"Payment amount exceeds maximum limit: ${MAX_PAYMENT_AMOUNT}")
            
            # Validate payment method
            payment_method = payment_data.get("payment_method", "").lower()
            if payment_method not in ["credit_card", "debit_card", "paypal", "bank_transfer"]:
                errors.append("Invalid payment method")
            
            span.set_attribute("validation.errors_count", len(errors))
            
            if errors:
                span.set_attribute("validation.status", "failed")
                span.record_exception(ValueError(f"Validation failed: {', '.join(errors)}"))
                raise ValueError(f"Validation failed: {', '.join(errors)}")
            
            span.set_attribute("validation.status", "success")
            logger.info(f"Payment request validated: {payment_data.get('order_id')}")
            
            return {
                "valid": True,
                "normalized_amount": float(amount),
                "validated_at": datetime.utcnow().isoformat()
            }
    
    def run_fraud_detection(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Run fraud detection on payment request"""
        with self.tracer.start_as_current_span("payment.fraud_detection") as span:
            span.set_attribute("fraud.enabled", FRAUD_DETECTION_ENABLED)
            span.set_attribute("fraud.customer_id", payment_data.get("customer_id"))
            span.set_attribute("fraud.amount", payment_data.get("amount", 0))
            
            if not FRAUD_DETECTION_ENABLED:
                span.set_attribute("fraud.status", "skipped")
                return {"fraud_detected": False, "risk_score": 0.0, "reason": "disabled"}
            
            # Simulate fraud detection logic
            time.sleep(random.uniform(0.1, 0.5))  # Simulate processing time
            
            # Calculate risk score based on various factors
            risk_factors = []
            risk_score = 0.0
            
            # Amount-based risk
            amount = payment_data.get("amount", 0)
            if amount > 5000:
                risk_score += 0.3
                risk_factors.append("high_amount")
            elif amount > 1000:
                risk_score += 0.1
                risk_factors.append("medium_amount")
            
            # Simulate customer history check
            customer_id = payment_data.get("customer_id")
            customer_key = f"customer_history:{customer_id}"
            
            # Check recent payment frequency
            recent_payments = redis_client.get(customer_key)
            if recent_payments:
                payment_count = int(recent_payments)
                if payment_count > 10:
                    risk_score += 0.4
                    risk_factors.append("high_frequency")
                elif payment_count > 5:
                    risk_score += 0.2
                    risk_factors.append("medium_frequency")
            
            # Simulate random fraud patterns (5% fraud rate)
            if random.random() < 0.05:
                risk_score += 0.8
                risk_factors.append("suspicious_pattern")
            
            # Payment method risk
            payment_method = payment_data.get("payment_method", "").lower()
            if payment_method in ["bank_transfer"]:
                risk_score += 0.1
                risk_factors.append("high_risk_method")
            
            fraud_detected = risk_score > 0.7
            
            span.set_attribute("fraud.risk_score", risk_score)
            span.set_attribute("fraud.detected", fraud_detected)
            span.set_attribute("fraud.factors", ",".join(risk_factors))
            
            # Record fraud detection metrics
            fraud_detection_counter.add(1, {
                "result": "detected" if fraud_detected else "clean",
                "customer_id": customer_id
            })
            
            if fraud_detected:
                logger.warning(f"Fraud detected for order {payment_data.get('order_id')}: risk_score={risk_score}")
            else:
                logger.info(f"Fraud check passed for order {payment_data.get('order_id')}: risk_score={risk_score}")
            
            return {
                "fraud_detected": fraud_detected,
                "risk_score": risk_score,
                "risk_factors": risk_factors,
                "checked_at": datetime.utcnow().isoformat()
            }
    
    def process_payment_gateway(self, payment_data: Dict[str, Any]) -> Dict[str, Any]:
        """Simulate payment gateway processing"""
        with self.tracer.start_as_current_span("payment.gateway_processing") as span:
            transaction_id = str(uuid.uuid4())
            span.set_attribute("payment.transaction_id", transaction_id)
            span.set_attribute("payment.gateway", "mock_gateway")
            
            try:
                # Simulate gateway processing time
                processing_time = random.uniform(1.0, 3.0)
                time.sleep(processing_time)
                
                span.set_attribute("payment.gateway_processing_time", processing_time)
                
                # Simulate payment success/failure (95% success rate)
                success = random.random() > 0.05
                
                if success:
                    status = "approved"
                    authorization_code = f"AUTH-{random.randint(100000, 999999)}"
                    span.set_attribute("payment.authorization_code", authorization_code)
                    span.set_attribute("payment.gateway_status", "approved")
                    
                    logger.info(f"Payment approved: {transaction_id}")
                    
                    return {
                        "status": status,
                        "transaction_id": transaction_id,
                        "authorization_code": authorization_code,
                        "gateway_response_time": processing_time,
                        "processed_at": datetime.utcnow().isoformat()
                    }
                else:
                    # Simulate different failure reasons
                    failure_reasons = [
                        "insufficient_funds",
                        "card_declined",
                        "expired_card",
                        "invalid_cvv",
                        "gateway_timeout"
                    ]
                    failure_reason = random.choice(failure_reasons)
                    
                    span.set_attribute("payment.gateway_status", "declined")
                    span.set_attribute("payment.failure_reason", failure_reason)
                    
                    logger.warning(f"Payment declined: {transaction_id} - {failure_reason}")
                    
                    return {
                        "status": "declined",
                        "transaction_id": transaction_id,
                        "failure_reason": failure_reason,
                        "gateway_response_time": processing_time,
                        "processed_at": datetime.utcnow().isoformat()
                    }
                    
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("payment.gateway_error", str(e))
                logger.error(f"Gateway processing error: {e}")
                raise
    
    def save_payment_record(self, payment_data: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
        """Save payment record to Redis"""
        with self.tracer.start_as_current_span("payment.save_record") as span:
            transaction_id = result.get("transaction_id")
            span.set_attribute("payment.transaction_id", transaction_id)
            
            try:
                # Prepare payment record
                payment_record = {
                    **payment_data,
                    **result,
                    "created_at": datetime.utcnow().isoformat(),
                    "processing_node": os.getenv("HOSTNAME", "unknown")
                }
                
                # Save to Redis with 7 day expiration
                redis_key = f"payment:{transaction_id}"
                redis_client.setex(
                    redis_key,
                    604800,  # 7 days
                    json.dumps(payment_record)
                )
                
                # Update customer payment history
                customer_id = payment_data.get("customer_id")
                customer_key = f"customer_history:{customer_id}"
                redis_client.incr(customer_key)
                redis_client.expire(customer_key, 86400)  # Reset daily
                
                span.set_attribute("payment.storage_key", redis_key)
                span.set_attribute("payment.ttl", 604800)
                
                logger.info(f"Payment record saved: {transaction_id}")
                
                return payment_record
                
            except Exception as e:
                span.record_exception(e)
                span.set_attribute("payment.save_error", str(e))
                logger.error(f"Failed to save payment record: {e}")
                raise

# Initialize payment processor
payment_processor = PaymentProcessor()

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "payment-service",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    })

@app.route("/metrics", methods=["GET"])
def metrics():
    """Prometheus metrics endpoint"""
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}

@app.route("/process", methods=["POST"])
def process_payment():
    """Process a payment with full distributed tracing"""
    start_time = time.time()
    
    with tracer.start_as_current_span("payment.process_request") as span:
        try:
            # Get request data
            payment_data = request.get_json()
            if not payment_data:
                raise ValueError("No payment data provided")
            
            order_id = payment_data.get("order_id")
            amount = payment_data.get("amount", 0)
            customer_id = payment_data.get("customer_id")
            
            span.set_attribute("payment.order_id", order_id)
            span.set_attribute("payment.amount", amount)
            span.set_attribute("payment.customer_id", customer_id)
            
            logger.info(f"Processing payment for order: {order_id}, amount: ${amount}")
            
            # Step 1: Validate payment request
            validation_result = payment_processor.validate_payment_request(payment_data)
            
            # Step 2: Run fraud detection
            fraud_result = payment_processor.run_fraud_detection(payment_data)
            if fraud_result["fraud_detected"]:
                raise ValueError(f"Payment blocked due to fraud detection: {fraud_result['risk_factors']}")
            
            # Step 3: Process through payment gateway
            gateway_result = payment_processor.process_payment_gateway(payment_data)
            
            # Step 4: Save payment record
            payment_record = payment_processor.save_payment_record(payment_data, gateway_result)
            
            # Record metrics
            processing_time = time.time() - start_time
            payment_counter.add(1, {
                "status": gateway_result["status"],
                "method": payment_data.get("payment_method", "unknown"),
                "customer_id": customer_id
            })
            payment_amount_histogram.record(amount, {"currency": payment_data.get("currency", "USD")})
            payment_processing_time.record(processing_time)
            payment_status_counter.add(1, {"status": gateway_result["status"]})
            
            span.set_attribute("payment.processing_time", processing_time)
            span.set_attribute("payment.final_status", gateway_result["status"])
            
            logger.info(f"Payment processed: {gateway_result['transaction_id']} - {gateway_result['status']} in {processing_time:.2f}s")
            
            return jsonify({
                "success": True,
                "transaction_id": gateway_result["transaction_id"],
                "status": gateway_result["status"],
                "amount": amount,
                "processing_time": processing_time,
                "authorization_code": gateway_result.get("authorization_code"),
                "fraud_check": {
                    "risk_score": fraud_result["risk_score"],
                    "fraud_detected": fraud_result["fraud_detected"]
                }
            }), 200 if gateway_result["status"] == "approved" else 402
            
        except ValueError as e:
            # Record failure metrics
            processing_time = time.time() - start_time
            payment_counter.add(1, {"status": "validation_failed"})
            payment_status_counter.add(1, {"status": "validation_failed"})
            payment_processing_time.record(processing_time)
            
            span.record_exception(e)
            span.set_attribute("payment.error", str(e))
            span.set_attribute("payment.final_status", "validation_failed")
            
            logger.error(f"Payment validation failed: {e}")
            
            return jsonify({
                "success": False,
                "error": str(e),
                "error_type": "validation_error"
            }), 400
            
        except Exception as e:
            # Record error metrics
            processing_time = time.time() - start_time
            payment_counter.add(1, {"status": "error"})
            payment_status_counter.add(1, {"status": "error"})
            payment_processing_time.record(processing_time)
            
            span.record_exception(e)
            span.set_attribute("payment.error", str(e))
            span.set_attribute("payment.final_status", "error")
            
            logger.error(f"Payment processing failed: {e}")
            
            return jsonify({
                "success": False,
                "error": "Internal server error",
                "error_type": "processing_error"
            }), 500

@app.route("/status/<transaction_id>", methods=["GET"])
def get_payment_status(transaction_id):
    """Get payment status by transaction ID"""
    with tracer.start_as_current_span("payment.get_status") as span:
        span.set_attribute("payment.transaction_id", transaction_id)
        
        try:
            # Retrieve from Redis
            redis_key = f"payment:{transaction_id}"
            payment_data = redis_client.get(redis_key)
            
            if not payment_data:
                span.set_attribute("payment.found", False)
                return jsonify({
                    "success": False,
                    "error": "Payment not found"
                }), 404
            
            payment_record = json.loads(payment_data)
            span.set_attribute("payment.found", True)
            span.set_attribute("payment.status", payment_record.get("status"))
            
            return jsonify({
                "success": True,
                "payment": payment_record
            })
            
        except Exception as e:
            span.record_exception(e)
            logger.error(f"Failed to retrieve payment {transaction_id}: {e}")
            
            return jsonify({
                "success": False,
                "error": "Failed to retrieve payment"
            }), 500

@app.route("/refund", methods=["POST"])
def process_refund():
    """Process a payment refund"""
    with tracer.start_as_current_span("payment.process_refund") as span:
        try:
            refund_data = request.get_json()
            transaction_id = refund_data.get("transaction_id")
            refund_amount = refund_data.get("amount")
            
            span.set_attribute("payment.transaction_id", transaction_id)
            span.set_attribute("payment.refund_amount", refund_amount)
            
            # Retrieve original payment
            redis_key = f"payment:{transaction_id}"
            payment_data = redis_client.get(redis_key)
            
            if not payment_data:
                return jsonify({
                    "success": False,
                    "error": "Original payment not found"
                }), 404
            
            payment_record = json.loads(payment_data)
            
            # Validate refund
            if payment_record.get("status") != "approved":
                return jsonify({
                    "success": False,
                    "error": "Cannot refund non-approved payment"
                }), 400
            
            original_amount = payment_record.get("amount", 0)
            if refund_amount > original_amount:
                return jsonify({
                    "success": False,
                    "error": "Refund amount exceeds original payment"
                }), 400
            
            # Process refund (simulate)
            refund_id = str(uuid.uuid4())
            time.sleep(random.uniform(0.5, 1.5))  # Simulate processing
            
            refund_record = {
                "refund_id": refund_id,
                "original_transaction_id": transaction_id,
                "amount": refund_amount,
                "status": "completed",
                "processed_at": datetime.utcnow().isoformat()
            }
            
            # Save refund record
            refund_key = f"refund:{refund_id}"
            redis_client.setex(refund_key, 604800, json.dumps(refund_record))
            
            span.set_attribute("payment.refund_id", refund_id)
            span.set_attribute("payment.refund_status", "completed")
            
            logger.info(f"Refund processed: {refund_id} for ${refund_amount}")
            
            return jsonify({
                "success": True,
                "refund_id": refund_id,
                "status": "completed",
                "amount": refund_amount
            })
            
        except Exception as e:
            span.record_exception(e)
            logger.error(f"Refund processing failed: {e}")
            
            return jsonify({
                "success": False,
                "error": "Refund processing failed"
            }), 500

if __name__ == "__main__":
    # Start the application
    logger.info("Starting Payment Service with OpenTelemetry tracing")
    app.run(host="0.0.0.0", port=5002, debug=False)