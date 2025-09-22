# Multi-stage Dockerfile for Payment service with OpenTelemetry
FROM python:3.11-slim as builder

# Set build arguments
ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETARCH

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Production stage
FROM python:3.11-slim

# Set metadata
LABEL maintainer="himanshu8693@gmail.com"
LABEL description="Payment Service with OpenTelemetry distributed tracing"
LABEL version="1.0.0"

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r appuser \
    && useradd -r -g appuser appuser

# Set working directory
WORKDIR /app

# Copy Python packages from builder stage
COPY --from=builder /root/.local /home/appuser/.local

# Copy application code
COPY app.py .

# Update PATH to include user packages
ENV PATH="/home/appuser/.local/bin:${PATH}"

# Set environment variables
ENV FLASK_APP=app.py
ENV FLASK_ENV=production
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# OpenTelemetry environment variables
ENV OTEL_SERVICE_NAME="payment-service"
ENV OTEL_SERVICE_VERSION="1.0.0"
ENV OTEL_RESOURCE_ATTRIBUTES="service.name=payment-service,service.version=1.0.0,service.namespace=distributed-tracing-demo"
ENV OTEL_EXPORTER_JAEGER_AGENT_HOST="jaeger-agent"
ENV OTEL_EXPORTER_JAEGER_AGENT_PORT="6831"

# Redis configuration
ENV REDIS_HOST="redis"
ENV REDIS_PORT="6379"
ENV REDIS_PASSWORD=""

# Payment service configuration
ENV FRAUD_DETECTION_ENABLED="true"
ENV MAX_PAYMENT_AMOUNT="10000.0"
ENV PAYMENT_GATEWAY_TIMEOUT="30"

# Create non-root user and switch to it
RUN chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5002/health || exit 1

# Expose port
EXPOSE 5002

# Run the application with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:5002", "--workers", "2", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-", "app:app"]