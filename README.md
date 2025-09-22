# Project 6: Distributed Tracing with Full Observability Stack

## Overview

This project demonstrates a comprehensive **distributed tracing and observability solution** for microservices architecture. It implements end-to-end tracing using **OpenTelemetry**, combines it with **HashiStack** (Consul + Vault) for service discovery and secrets management, and provides complete observability through **EFK stack** (logging), **Prometheus/Grafana** (metrics), and **Jaeger** (tracing).

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         Distributed Tracing Observability Stack                 │
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────────┐ │
│  │                           APPLICATION SERVICES                              │ │
│  │                                                                             │ │
│  │  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌──────────────┐ │ │
│  │  │ API Service │───▶│Order Service│───▶│Payment Svc  │    │    Redis     │ │ │
│  │  │ Flask:5000  │    │ Flask:5001  │    │ Flask:5002  │    │ Cache:6379   │ │ │
│  │  │             │    │             │    │             │    │              │ │ │
│  │  │ • Gateway   │    │ • Orders    │    │ • Payments  │    │ • Sessions   │ │ │
│  │  │ • Auth      │    │ • Inventory │    │ • Fraud Det │    │ • Cache      │ │ │
│  │  │ • Routing   │    │ • Business  │    │ • External  │    │ • State      │ │ │
│  │  └─────────────┘    └─────────────┘    └─────────────┘    └──────────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────────────┘ │
│                                       │                                           │
│                                       ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐ │
│  │                         OPENTELEMETRY TRACING LAYER                        │ │
│  │                                                                             │ │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────────────┐ │ │
│  │  │ Auto-Instrument │  │ Manual Spans    │  │ Context Propagation         │ │ │
│  │  │ • Flask         │  │ • Business      │  │ • HTTP Headers              │ │ │
│  │  │ • Redis         │  │ • Database      │  │ • Service Calls             │ │ │
│  │  │ • HTTP Requests │  │ • Custom Logic  │  │ • Trace Correlation         │ │ │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────────────┘ │
│                                       │                                           │
│                                       ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐ │
│  │                           HASHISTACK INFRASTRUCTURE                        │ │
│  │                                                                             │ │
│  │  ┌─────────────────────────┐              ┌─────────────────────────────┐  │ │
│  │  │        Consul:8500      │              │        Vault:8200           │  │ │
│  │  │ ┌─────────────────────┐ │              │ ┌─────────────────────────┐ │  │ │
│  │  │ │ Service Discovery   │ │              │ │ Secrets Management      │ │  │ │
│  │  │ │ Health Checks       │ │              │ │ Dynamic Credentials     │ │  │ │
│  │  │ │ Configuration       │ │              │ │ Encryption Service      │ │  │ │
│  │  │ │ Service Mesh        │ │              │ │ Identity-based Access   │ │  │ │
│  │  │ └─────────────────────┘ │              │ └─────────────────────────┘ │  │ │
│  │  └─────────────────────────┘              └─────────────────────────────┘  │ │
│  └─────────────────────────────────────────────────────────────────────────────┘ │
│                                       │                                           │
│                                       ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────────┐ │
│  │                         OBSERVABILITY STACK                                │ │
│  │                                                                             │ │
│  │  ┌──────────────────┐ ┌──────────────────┐ ┌──────────────────────────────┐ │ │
│  │  │   TRACING        │ │   METRICS        │ │         LOGGING              │ │ │
│  │  │ ┌──────────────┐ │ │ ┌──────────────┐ │ │ ┌─────────────────────────┐ │ │ │
│  │  │ │ Jaeger:16686 │ │ │ │ Prometheus   │ │ │ │ Elasticsearch:9200      │ │ │ │
│  │  │ │ • Trace UI   │ │ │ │ :9090        │ │ │ │ • Log Storage          │ │ │ │
│  │  │ │ • Service    │ │ │ │ • Metrics    │ │ │ │ • Search Engine        │ │ │ │
│  │  │ │   Map        │ │ │ │   Collection │ │ │ │ • Indexing             │ │ │ │
│  │  │ │ • Trace      │ │ │ │ • Alerting   │ │ │ └─────────────────────────┘ │ │ │
│  │  │ │   Analysis   │ │ │ │              │ │ │ ┌─────────────────────────┐ │ │ │
│  │  │ └──────────────┘ │ │ │ Grafana:3000 │ │ │ │ Fluentd:24224           │ │ │ │
│  │  └──────────────────┘ │ │ • Dashboards │ │ │ │ • Log Collection        │ │ │ │
│  │                       │ │ • Visualization │ │ │ • Processing            │ │ │ │
│  │                       │ │ • Correlation │ │ │ • Forwarding            │ │ │ │
│  │                       │ └──────────────┘ │ │ └─────────────────────────┘ │ │ │
│  │                       │ AlertMgr:9093   │ │ ┌─────────────────────────┐ │ │ │
│  │                       │ • Alert Routing │ │ │ Kibana:5601             │ │ │ │
│  │                       │ • Notifications │ │ │ • Log Visualization     │ │ │ │
│  │                       │ • Silencing     │ │ │ • Dashboard Creation    │ │ │ │
│  │                       └──────────────────┘ │ │ • Query Interface       │ │ │ │
│  │                                             │ └─────────────────────────┘ │ │ │
│  │  └──────────────────────────────────────────────────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────────────────────────────────┘ │
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────────┐ │
│  │                              DATA FLOW                                     │ │
│  │                                                                             │ │
│  │  Request → API Service → Order Service → Payment Service → Redis          │ │
│  │      ↓           ↓              ↓              ↓            ↓              │ │
│  │  Traces → OpenTelemetry SDK → Jaeger Agent → Jaeger Collector             │ │
│  │      ↓           ↓              ↓              ↓                           │ │
│  │  Metrics → Prometheus Endpoints → Prometheus Server → Grafana             │ │
│  │      ↓           ↓               ↓               ↓                         │ │
│  │  Logs → Container Logs → Fluentd → Elasticsearch → Kibana                │ │
│  └─────────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────────┘
```

## 📁 Complete Project Structure

```
6-distributed-tracing-observability/
│
├── 📂 .github/                        # GitHub Actions CI/CD
│   └── workflows/
│       ├── build-api-service.yml      # CI/CD for API service
│       ├── build-order-service.yml    # CI/CD for order service
│       └── build-payment-service.yml  # CI/CD for payment service
│
├── 📂 services/                       # Microservices Applications
│   ├── 📂 api-service/                # Primary API Gateway
│   │   ├── app.py                     # Flask app with OpenTelemetry
│   │   ├── Dockerfile                 # Multi-stage container build
│   │   ├── requirements.txt           # Python dependencies
│   │   └── tests/                     # Unit tests with tracing
│   │       ├── test_api_service.py    # Comprehensive test suite
│   │       └── __init__.py            # Test package init
│   │
│   ├── 📂 order-service/              # Order Management Service
│   │   ├── app.py                     # Order processing with tracing
│   │   ├── Dockerfile                 # Optimized container build
│   │   ├── requirements.txt           # Python dependencies
│   │   └── tests/                     # Business logic tests
│   │       ├── test_order_service.py  # Order processing tests
│   │       └── __init__.py            # Test package init
│   │
│   └── 📂 payment-service/            # Payment Processing Service
│       ├── app.py                     # Payment logic with fraud detection
│       ├── Dockerfile                 # Secure container build
│       ├── requirements.txt           # Python dependencies
│       └── tests/                     # Payment processing tests
│           ├── test_payment_service.py # Payment & fraud tests
│           └── __init__.py            # Test package init
│
├── 📂 infrastructure/                 # Infrastructure as Code
│   │
│   ├── 📂 hashistack/                 # HashiCorp Stack
│   │   ├── 📂 consul/                 # Service Discovery & Mesh
│   │   │   ├── consul.hcl             # Consul server configuration
│   │   │   ├── consul-client.hcl      # Client configuration
│   │   │   └── services.hcl           # Service definitions
│   │   │
│   │   └── 📂 vault/                  # Secrets Management
│   │       ├── vault.hcl              # Vault server configuration
│   │       ├── policies.hcl           # Access policies
│   │       └── secrets.hcl            # Secret engine configuration
│   │
│   ├── 📂 observability/              # Full Observability Stack
│   │   │
│   │   ├── 📂 prometheus/             # Metrics Collection
│   │   │   ├── prometheus.yml         # Prometheus configuration
│   │   │   └── alert_rules.yml        # Alerting rules
│   │   │
│   │   ├── 📂 grafana/                # Metrics Visualization
│   │   │   ├── grafana.ini            # Grafana configuration
│   │   │   └── datasources.json       # Data source definitions
│   │   │
│   │   ├── 📂 alertmanager/           # Alert Management
│   │   │   └── alertmanager.yml       # Alert routing configuration
│   │   │
│   │   └── 📂 efk/                    # Logging Stack
│   │       ├── elasticsearch.yml      # Elasticsearch configuration
│   │       ├── fluentd.conf          # Log collection configuration
│   │       └── kibana.yml            # Kibana configuration
│   │
│   └── 📂 tracing/                    # Distributed Tracing
│       ├── 📂 jaeger/                 # Primary tracing backend
│       │   ├── jaeger.yml             # Jaeger configuration
│       │   └── sampling.json          # Sampling strategies
│       │
│       └── 📂 zipkin/                 # Alternative tracing (optional)
│           └── zipkin.yml             # Zipkin configuration
│
├── 📂 k8s-manifests/                  # Kubernetes Deployments
│   ├── 📂 api-service/                # API Service K8s Resources
│   │   ├── deployment.yaml            # API service deployment
│   │   └── service.yaml               # API service definition
│   │
│   ├── 📂 order-service/              # Order Service K8s Resources
│   │   ├── deployment.yaml            # Order service deployment
│   │   └── service.yaml               # Order service definition
│   │
│   ├── 📂 payment-service/            # Payment Service K8s Resources
│   │   ├── deployment.yaml            # Payment service deployment
│   │   └── service.yaml               # Payment service definition
│   │
│   └── 📂 redis/                      # Redis Cache K8s Resources
│       ├── deployment.yaml            # Redis deployment
│       └── service.yaml               # Redis service definition
│
├── 📂 docs/                           # Comprehensive Documentation
│   ├── ARCHITECTURE.md                # Detailed architecture guide
│   ├── DEPLOYMENT.md                  # Step-by-step deployment
│   ├── TRACING_GUIDE.md              # OpenTelemetry implementation
│   └── TROUBLESHOOTING.md            # Common issues & solutions
│
├── 📄 docker-compose.yml              # Local development environment
├── 📄 README.md                       # This comprehensive guide
└── 📄 .gitignore                      # Git ignore patterns
```

## 🎯 Key Features & Implementation Highlights

### 🔍 **Advanced Distributed Tracing**
- **OpenTelemetry SDK Integration**: Full instrumentation across all Python Flask services
- **Automatic Instrumentation**: Flask, Redis, HTTP requests automatically traced
- **Manual Span Creation**: Custom business logic spans for detailed analysis
- **Context Propagation**: Seamless trace context across service boundaries
- **Sampling Strategies**: Configurable sampling rates for production environments
- **Trace Correlation**: Connect distributed traces with logs and metrics

### 🏗️ **HashiStack Infrastructure**
- **Consul Service Discovery**: 
  - Automatic service registration and health checking
  - Service mesh capabilities with Consul Connect
  - Dynamic configuration management
  - Multi-datacenter awareness
- **Vault Secrets Management**:
  - Centralized secret storage and retrieval
  - Dynamic database credentials
  - Encryption as a service
  - Identity-based access control
  - Secret rotation and lifecycle management

### 📊 **Comprehensive Observability**

#### **Distributed Tracing (Jaeger)**
- **Service Map Visualization**: Understand service dependencies
- **Performance Analysis**: Identify bottlenecks and latency issues
- **Error Tracking**: Root cause analysis for failures
- **Dependency Analysis**: Service interaction patterns

#### **Metrics Collection (Prometheus + Grafana)**
- **Application Metrics**: Request rates, response times, error rates
- **Infrastructure Metrics**: CPU, memory, disk, network utilization
- **Business Metrics**: Order counts, payment volumes, user activities
- **Custom Dashboards**: Real-time visualization and alerting

#### **Centralized Logging (EFK Stack)**
- **Structured Logging**: JSON formatted logs with trace correlation
- **Log Aggregation**: Centralized collection from all services
- **Search & Analysis**: Full-text search and log correlation
- **Log Retention**: Configurable retention policies

#### **Alerting & Monitoring**
- **Prometheus Alerting**: Custom alert rules for SLA monitoring
- **Alertmanager**: Alert routing, grouping, and silencing
- **Grafana Alerts**: Visual alerting with dashboard integration
- **Multi-channel Notifications**: Email, Slack, PagerDuty integration

### 🚀 **DevOps & Automation**

#### **CI/CD Pipelines (GitHub Actions)**
- **Multi-Service Builds**: Parallel builds for all microservices
- **Multi-Architecture Support**: AMD64 and ARM64 container builds
- **Security Scanning**: Container vulnerability scanning
- **Automated Testing**: Unit tests with tracing validation
- **GitOps Deployment**: Automated Kubernetes deployments

#### **Container Orchestration**
- **Docker Compose**: Local development environment
- **Kubernetes**: Production-ready container orchestration
- **Health Checks**: Comprehensive liveness and readiness probes
- **Resource Management**: CPU and memory limits and requests
- **Auto-scaling**: Horizontal Pod Autoscaling based on metrics

#### **Infrastructure as Code**
- **Declarative Configuration**: All infrastructure defined in code
- **Version Control**: Infrastructure changes tracked in Git
- **Environment Consistency**: Identical configuration across environments
- **Disaster Recovery**: Reproducible infrastructure deployment

## 🚀 Complete Quick Start Guide

### 📋 Prerequisites & System Requirements

#### **Required Software**
```bash
# Container Runtime
Docker Engine 24.0+ with Docker Compose 2.20+

# Kubernetes (Choose one)
- Minikube 1.30+ OR
- Docker Desktop with Kubernetes enabled OR  
- Kind 0.18+ OR
- K3s/K3d

# Development Tools
- Git 2.40+
- kubectl 1.27+
- curl, jq, bc (for testing and validation)

# Optional but Recommended
- Helm 3.12+ (for advanced deployments)
- Visual Studio Code with Docker extension
```

#### **System Resources**
```bash
# Minimum Requirements
- RAM: 8GB available
- CPU: 4 cores
- Disk: 20GB free space
- Network: Internet access for image downloads

# Recommended for Optimal Performance
- RAM: 16GB available  
- CPU: 8 cores
- Disk: 50GB free space
- SSD storage for better I/O performance
```

#### **Operating System Support**
- ✅ **macOS**: 12.0+ (Intel/Apple Silicon)
- ✅ **Linux**: Ubuntu 20.04+, CentOS 8+, RHEL 8+
- ✅ **Windows**: Windows 11 with WSL2

### 🛠️ **Option 1: Docker Compose (Recommended for Development)**

#### **Step 1: Repository Setup**
```bash
# Clone the repository
git clone <your-repository-url>
cd 6-distributed-tracing-observability

# Verify project structure
ls -la
# Expected: .github/ services/ infrastructure/ k8s-manifests/ docs/ docker-compose.yml
```

#### **Step 2: Environment Preparation**
```bash
# Make sure Docker is running
docker --version
docker-compose --version

# Create required directories for persistent data
mkdir -p data/{redis,elasticsearch,grafana,prometheus,consul,vault}

# Set appropriate permissions
chmod -R 755 data/
```

#### **Step 3: Deploy the Complete Stack**
```bash
# Deploy all services with observability stack
docker-compose up -d

# Monitor the deployment progress
docker-compose logs -f

# Wait for all services to be healthy (2-3 minutes)
docker-compose ps
```

#### **Step 4: Initialize Vault (First-time setup)**
```bash
# Wait for Vault to be ready
docker-compose exec vault vault status

# Initialize Vault (development mode - already initialized)
# For production, run: docker-compose exec vault vault operator init

# Store sample secrets for demonstration
docker-compose exec vault vault kv put secret/database username=app_user password=secure_password
docker-compose exec vault vault kv put secret/api-keys payment_api=test_key_12345
```

#### **Step 5: Verify Deployment Health**
```bash
# Check all container status
docker-compose ps

# Verify service health endpoints
curl -f http://localhost:5000/health  # API Service
curl -f http://localhost:5001/health  # Order Service  
curl -f http://localhost:5002/health  # Payment Service

# Check observability stack
curl -f http://localhost:9090/-/healthy    # Prometheus
curl -f http://localhost:3000/api/health   # Grafana
curl -f http://localhost:16686/           # Jaeger UI
```

### ☸️ **Option 2: Kubernetes Deployment**

#### **Step 1: Kubernetes Cluster Setup**
```bash
# Option A: Using Minikube
minikube start --memory=8192 --cpus=4 --disk-size=20g
minikube addons enable ingress

# Option B: Using Docker Desktop
# Enable Kubernetes in Docker Desktop Settings

# Option C: Using Kind
kind create cluster --config=k8s-manifests/kind-config.yaml

# Verify cluster is ready
kubectl cluster-info
kubectl get nodes
```

#### **Step 2: Build and Load Container Images**
```bash
# Build all service images
docker build -t api-service:latest ./services/api-service/
docker build -t order-service:latest ./services/order-service/
docker build -t payment-service:latest ./services/payment-service/

# For Minikube: Load images into cluster
eval $(minikube docker-env)
docker build -t api-service:latest ./services/api-service/
docker build -t order-service:latest ./services/order-service/
docker build -t payment-service:latest ./services/payment-service/

# For Kind: Load images into cluster
kind load docker-image api-service:latest
kind load docker-image order-service:latest  
kind load docker-image payment-service:latest
```

#### **Step 3: Deploy Infrastructure Components**
```bash
# Create namespace for the project
kubectl create namespace distributed-tracing

# Deploy Redis (data store)
kubectl apply -f k8s-manifests/redis/ -n distributed-tracing

# Deploy HashiStack (Consul + Vault)
kubectl apply -f infrastructure/hashistack/ -n distributed-tracing

# Deploy Observability Stack (Prometheus, Grafana, Jaeger, EFK)
kubectl apply -f infrastructure/observability/ -n distributed-tracing
kubectl apply -f infrastructure/tracing/ -n distributed-tracing

# Wait for infrastructure to be ready
kubectl wait --for=condition=ready pod -l app=redis -n distributed-tracing --timeout=300s
kubectl wait --for=condition=ready pod -l app=consul -n distributed-tracing --timeout=300s
```

#### **Step 4: Deploy Application Services**
```bash
# Create secrets for Vault token
kubectl create secret generic vault-token --from-literal=token=dev-token -n distributed-tracing

# Deploy application services
kubectl apply -f k8s-manifests/api-service/ -n distributed-tracing
kubectl apply -f k8s-manifests/order-service/ -n distributed-tracing  
kubectl apply -f k8s-manifests/payment-service/ -n distributed-tracing

# Verify all deployments
kubectl get deployments -n distributed-tracing
kubectl get pods -n distributed-tracing
kubectl get services -n distributed-tracing
```

#### **Step 5: Set Up Port Forwarding for Access**
```bash
# Forward ports for key services (run in separate terminals)
kubectl port-forward svc/api-service 5000:5000 -n distributed-tracing &
kubectl port-forward svc/grafana 3000:3000 -n distributed-tracing &
kubectl port-forward svc/jaeger 16686:16686 -n distributed-tracing &
kubectl port-forward svc/prometheus 9090:9090 -n distributed-tracing &
kubectl port-forward svc/kibana 5601:5601 -n distributed-tracing &

# Or use a script to set up all port forwards
./scripts/setup-port-forwards.sh
```

### 🧪 **Step 6: Generate Test Data & Validate Tracing**

#### **Basic Functionality Testing**
```bash
# Test API service directly
curl -X GET http://localhost:5000/health
curl -X GET http://localhost:5000/api/status

# Test complete request flow (API -> Order -> Payment)
curl -X POST http://localhost:5000/api/orders \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "user123",
    "items": [
      {"product_id": "item1", "quantity": 2, "price": 29.99},
      {"product_id": "item2", "quantity": 1, "price": 49.99}
    ],
    "payment_method": "credit_card"
  }'

# Check order status
ORDER_ID=$(curl -s -X POST http://localhost:5000/api/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "user123", "items": [{"product_id": "item1", "quantity": 1, "price": 29.99}]}' | jq -r '.order_id')

curl -X GET "http://localhost:5000/api/orders/${ORDER_ID}"
```

#### **Load Testing for Trace Generation**
```bash
# Install hey (HTTP load testing tool)
# macOS: brew install hey
# Linux: go install github.com/rakyll/hey@latest

# Generate sustained load for 5 minutes
hey -z 5m -c 10 -q 5 \
  -m POST \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "load_test", "items": [{"product_id": "test_item", "quantity": 1, "price": 19.99}]}' \
  http://localhost:5000/api/orders

# Generate mixed traffic patterns
./scripts/generate-traffic.sh
```

## 🌐 Complete Access Points & Service URLs

| Service Category | Service Name | URL | Default Credentials | Purpose & Features |
|-----------------|--------------|-----|-------------------|-------------------|
| **📱 Application Services** |
| API Gateway | API Service | http://localhost:5000 | - | • Primary API endpoint<br>• Request routing & validation<br>• Authentication & rate limiting<br>• Trace context initiation |
| Business Logic | Order Service | http://localhost:5001 | - | • Order processing & validation<br>• Inventory management<br>• Business rule enforcement<br>• Order status tracking |
| Financial | Payment Service | http://localhost:5002 | - | • Payment processing<br>• Fraud detection algorithms<br>• External payment API integration<br>• Transaction logging |
| **🔍 Distributed Tracing** |
| Trace Visualization | Jaeger UI | http://localhost:16686 | - | • Service dependency mapping<br>• Trace timeline analysis<br>• Performance bottleneck identification<br>• Error root cause analysis |
| **📊 Metrics & Monitoring** |
| Metrics Collection | Prometheus | http://localhost:9090 | - | • Metrics collection & storage<br>• Custom query interface (PromQL)<br>• Target discovery & health<br>• Alert rule evaluation |
| Visualization | Grafana | http://localhost:3000 | admin / admin | • Interactive dashboards<br>• Real-time metrics visualization<br>• Alert management interface<br>• Data source correlation |
| Alert Management | Alertmanager | http://localhost:9093 | - | • Alert routing & grouping<br>• Notification management<br>• Alert silencing & inhibition<br>• Integration with external systems |
| **📝 Centralized Logging** |
| Log Storage | Elasticsearch | http://localhost:9200 | - | • Distributed log storage<br>• Full-text search capabilities<br>• Index management<br>• Cluster health monitoring |
| Log Visualization | Kibana | http://localhost:5601 | - | • Log search & analysis<br>• Custom dashboard creation<br>• Data visualization<br>• Index pattern management |
| **🏗️ Infrastructure Services** |
| Service Discovery | Consul | http://localhost:8500 | - | • Service registration & discovery<br>• Health check monitoring<br>• Key-value configuration store<br>• Service mesh coordination |
| Secrets Management | Vault | http://localhost:8200 | root-token | • Secret storage & retrieval<br>• Dynamic credential generation<br>• Encryption as a service<br>• Access policy management |
| Cache & Sessions | Redis | localhost:6379 | - | • Application-level caching<br>• Session storage<br>• Rate limiting counters<br>• Temporary data storage |
| **📈 System Monitoring** |
| Node Metrics | Node Exporter | http://localhost:9100 | - | • System resource metrics<br>• Hardware monitoring<br>• Performance statistics<br>• OS-level insights |
| Container Metrics | cAdvisor | http://localhost:8080 | - | • Container resource usage<br>• Docker metrics collection<br>• Performance monitoring<br>• Resource limit tracking |

### 🔑 **Key API Endpoints**

#### **API Service (Port 5000)**
```bash
# Health & Status
GET  /health              # Service health check
GET  /metrics             # Prometheus metrics
GET  /api/status          # Detailed service status

# Order Management
POST /api/orders          # Create new order
GET  /api/orders/{id}     # Get order details
GET  /api/orders          # List all orders
PUT  /api/orders/{id}     # Update order status

# System Information  
GET  /api/trace-info      # Current trace context
GET  /api/dependencies    # Service dependency check
```

#### **Order Service (Port 5001)**
```bash
# Service Management
GET  /health              # Service health check
GET  /metrics             # Prometheus metrics endpoint

# Order Processing
POST /orders              # Process order
GET  /orders/{id}         # Get order status
PUT  /orders/{id}/status  # Update order status
GET  /inventory/{item}    # Check inventory levels
```

#### **Payment Service (Port 5002)**
```bash
# Service Management
GET  /health              # Service health check  
GET  /metrics             # Prometheus metrics

# Payment Processing
POST /payments            # Process payment
GET  /payments/{id}       # Get payment status
POST /payments/validate   # Validate payment details
GET  /fraud-check/{id}    # Fraud detection results
```

## 🎮 **Step 7: Exploring the Observability Stack**

### 🔍 **Distributed Tracing with Jaeger**

#### **Viewing Service Map**
1. Open Jaeger UI: http://localhost:16686
2. Click "Service Map" tab to see service dependencies
3. Observe the flow: API Service → Order Service → Payment Service

#### **Analyzing Individual Traces**
```bash
# Generate a traced request
TRACE_ID=$(curl -s -X POST http://localhost:5000/api/orders \
  -H "Content-Type: application/json" \
  -d '{"customer_id": "trace_test", "items": [{"product_id": "test", "quantity": 1, "price": 10.00}]}' \
  -w "%{http_code}" | jq -r '.trace_id')

echo "Generated Trace ID: $TRACE_ID"
```

1. Copy the trace ID from the response
2. In Jaeger UI, search for the trace ID
3. Analyze the trace timeline:
   - **Root Span**: API Service request handling
   - **Child Spans**: Order validation, payment processing
   - **Database Spans**: Redis operations
   - **HTTP Spans**: Inter-service communication

### 📊 **Metrics Visualization with Grafana**

#### **Pre-built Dashboards**
1. Open Grafana: http://localhost:3000 (admin/admin)
2. Navigate to "Dashboards" → "Browse"
3. Available dashboards:
   - **Application Performance**: Request rates, response times, error rates
   - **Infrastructure Monitoring**: CPU, memory, disk, network
   - **Service Health**: Health check status, dependency health
   - **Business Metrics**: Order volumes, payment success rates

#### **Creating Custom Queries**
```promql
# Request rate by service
rate(http_requests_total[5m])

# 95th percentile response time
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Error rate percentage
rate(http_requests_total{status="error"}[5m]) / rate(http_requests_total[5m]) * 100
```

### 📝 **Log Analysis with EFK Stack**

#### **Accessing Kibana**
1. Open Kibana: http://localhost:5601
2. Go to "Discover" to browse logs
3. Create index pattern: `fluentd-*`
4. Filter logs by:
   - Service name: `service.name: "api-service"`
   - Trace ID: `trace.id: "your-trace-id"`
   - Log level: `level: "ERROR"`

#### **Correlating Logs with Traces**
```bash
# Find logs for a specific trace
curl -X GET "http://localhost:9200/fluentd-*/_search" \
  -H "Content-Type: application/json" \
  -d '{
    "query": {
      "match": {
        "trace.id": "your-trace-id-here"
      }
    }
  }'
```

### 🏗️ **HashiStack Operations**

#### **Consul Service Discovery**
```bash
# View registered services
curl http://localhost:8500/v1/catalog/services

# Check service health
curl http://localhost:8500/v1/health/service/api-service

# Query service instances
curl http://localhost:8500/v1/catalog/service/order-service
```

#### **Vault Secrets Management**
```bash
# List secret engines
docker-compose exec vault vault secrets list

# Store application secrets
docker-compose exec vault vault kv put secret/app \
  database_url="postgresql://user:pass@db:5432/app" \
  api_key="super-secret-key-12345"

# Retrieve secrets
docker-compose exec vault vault kv get secret/app

# Create dynamic database credentials (if DB configured)
docker-compose exec vault vault write database/config/postgresql \
  plugin_name=postgresql-database-plugin \
  connection_url="postgresql://{{username}}:{{password}}@postgres:5432/app" \
  allowed_roles="app-role"
```

## 🛠️ **Advanced Configuration & Customization**

### 🔧 **OpenTelemetry Configuration**

#### **Custom Sampling Configuration**
```python
# In services/api-service/app.py
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

# Configure sampling rate (10% of traces)
tracer_provider = TracerProvider(
    resource=Resource.create({ResourceAttributes.SERVICE_NAME: "api-service"}),
    sampler=TraceIdRatioBased(0.1)  # Sample 10% of traces
)
```

#### **Custom Span Attributes**
```python
# Add business context to spans
@app.route('/api/orders', methods=['POST'])
def create_order():
    with tracer.start_as_current_span("create_order") as span:
        span.set_attribute("order.customer_id", customer_id)
        span.set_attribute("order.value", total_amount)
        span.set_attribute("order.items_count", len(items))
        # ... business logic
```

### 📊 **Custom Prometheus Metrics**

#### **Application-Specific Metrics**
```python
from prometheus_client import Counter, Histogram, Gauge

# Business metrics
orders_total = Counter('orders_total', 'Total number of orders', ['status'])
order_value = Histogram('order_value_dollars', 'Order value in dollars')
active_users = Gauge('active_users_current', 'Current active users')

# Usage in application
orders_total.labels(status='completed').inc()
order_value.observe(order_amount)
active_users.set(get_active_user_count())
```

### 🚨 **Custom Alerting Rules**

#### **Prometheus Alert Rules** (`infrastructure/observability/prometheus/alert_rules.yml`)
```yaml
groups:
- name: application_alerts
  rules:
  - alert: HighErrorRate
    expr: rate(http_requests_total{status="error"}[5m]) / rate(http_requests_total[5m]) > 0.05
    for: 5m
    labels:
      severity: warning
    annotations:
      summary: "High error rate detected"
      description: "Error rate is {{ $value | humanizePercentage }} for {{ $labels.service }}"

  - alert: ServiceDown
    expr: up == 0
    for: 1m
    labels:
      severity: critical
    annotations:
      summary: "Service is down"
      description: "{{ $labels.instance }} of {{ $labels.job }} has been down for more than 1 minute"
```

### 🔄 **Environment Management**

#### **Development Environment**
```bash
# Use docker-compose for local development
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d

# Enable debug logging
export OTEL_LOG_LEVEL=DEBUG
export LOG_LEVEL=DEBUG
```

#### **Production Environment**
```bash
# Use Kubernetes for production
kubectl apply -f k8s-manifests/ -n production

# Configure production sampling
export OTEL_TRACES_SAMPLER=traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.01  # 1% sampling rate
```

## 🧹 **Cleanup & Maintenance**

### 🐳 **Docker Compose Cleanup**
```bash
# Stop all services
docker-compose down

# Remove all data volumes (WARNING: destroys all data)
docker-compose down -v

# Remove all images
docker-compose down --rmi all

# Complete cleanup including networks
docker-compose down -v --rmi all --remove-orphans
```

### ☸️ **Kubernetes Cleanup**
```bash
# Delete all resources in namespace
kubectl delete namespace distributed-tracing

# Or delete specific components
kubectl delete -f k8s-manifests/ -n distributed-tracing
kubectl delete -f infrastructure/ -n distributed-tracing

# Clean up port-forwards
pkill -f "kubectl port-forward"
```

### 🔧 **Maintenance Tasks**
```bash
# Rotate logs
docker-compose exec elasticsearch curl -X POST "localhost:9200/_forcemerge"

# Clear Redis cache
docker-compose exec redis redis-cli FLUSHALL

# Backup Grafana dashboards
curl -X GET http://admin:admin@localhost:3000/api/search?type=dash-db | \
  jq '.[].uid' | xargs -I {} curl -X GET http://admin:admin@localhost:3000/api/dashboards/uid/{} > grafana-backup.json

# Monitor disk usage
docker system df
kubectl top nodes
kubectl top pods -n distributed-tracing
```

## 💡 **Implementation Deep Dive**

### 🔍 **OpenTelemetry Tracing Implementation**

#### **Automatic Instrumentation**
- **Flask Instrumentation**: Automatically traces HTTP requests, responses, and routing
- **Redis Instrumentation**: Captures all Redis operations with timing information
- **HTTP Client Instrumentation**: Traces outbound HTTP requests between services
- **Context Propagation**: Seamless trace context transfer across service boundaries

#### **Manual Span Creation**
```python
# Business logic tracing
with tracer.start_as_current_span("order_validation") as span:
    span.set_attribute("order.id", order_id)
    span.set_attribute("order.value", order_value)
    span.add_event("Order validation started")
    
    # Validation logic here
    if is_valid:
        span.set_status(Status(StatusCode.OK))
    else:
        span.set_status(Status(StatusCode.ERROR, "Validation failed"))
        span.record_exception(ValidationError())
```

#### **Advanced Tracing Features**
- **Baggage Propagation**: Carry business context across service boundaries
- **Span Events**: Add timestamped events within spans for detailed analysis
- **Exception Recording**: Automatic exception capture with stack traces
- **Custom Attributes**: Business-specific metadata attached to spans

### 🏗️ **HashiStack Integration Patterns**

#### **Consul Service Discovery**
```python
# Dynamic service discovery
import consul

consul_client = consul.Consul(host='consul', port=8500)

def get_service_url(service_name):
    services = consul_client.health.service(service_name, passing=True)[1]
    if services:
        service = services[0]['Service']
        return f"http://{service['Address']}:{service['Port']}"
    raise ServiceDiscoveryError(f"No healthy instances of {service_name}")
```

#### **Vault Secrets Integration**
```python
# Dynamic secrets retrieval
import hvac

vault_client = hvac.Client(url='http://vault:8200', token=vault_token)

def get_database_credentials():
    secret = vault_client.secrets.kv.v2.read_secret_version(path='database')
    return secret['data']['data']  # Returns username, password
```

### 📊 **Observability Correlation Strategies**

#### **Trace-Log Correlation**
```python
# Inject trace context into logs
import logging
from opentelemetry import trace

class TraceContextFilter(logging.Filter):
    def filter(self, record):
        span = trace.get_current_span()
        if span:
            record.trace_id = format(span.get_span_context().trace_id, '032x')
            record.span_id = format(span.get_span_context().span_id, '016x')
        return True

# Configure logger with trace context
logging.getLogger().addFilter(TraceContextFilter())
```

#### **Metrics-Trace Integration**
```python
# Add trace context to metrics
from opentelemetry import trace
from prometheus_client import Counter

request_counter = Counter('http_requests_total', 'HTTP requests', ['method', 'endpoint', 'trace_id'])

@app.before_request
def before_request():
    span = trace.get_current_span()
    if span:
        trace_id = format(span.get_span_context().trace_id, '032x')
        request_counter.labels(
            method=request.method,
            endpoint=request.endpoint,
            trace_id=trace_id[:8]  # Short trace ID for cardinality control
        ).inc()
```

### 🚀 **Performance Optimization Techniques**

#### **Sampling Strategies**
- **Head Sampling**: Decision made at trace root (implemented)
- **Tail Sampling**: Decision after complete trace (advanced)
- **Adaptive Sampling**: Dynamic rate adjustment based on traffic

#### **Resource Management**
- **Batch Span Processing**: Efficient span export in batches
- **Memory Limits**: Span processor queue size limits
- **CPU Optimization**: Async processing for minimal latency impact

#### **Storage Optimization**
- **Trace Retention**: Configurable retention policies
- **Index Management**: Optimized Elasticsearch indices
- **Compression**: Efficient storage formats

### 🔒 **Security Implementation**

#### **Service-to-Service Security**
- **mTLS with Consul Connect**: Automatic mutual TLS between services
- **Identity-based Access**: Vault identity entities for services
- **Secret Rotation**: Automated credential rotation

#### **Observability Security**
- **RBAC**: Role-based access control for dashboards
- **Audit Logging**: Complete audit trail for all operations
- **Data Encryption**: Encryption at rest and in transit

## 🎓 **Comprehensive Learning Objectives**

### 🔍 **Distributed Tracing Mastery**
1. **OpenTelemetry Architecture**: Understanding SDKs, exporters, and processors
2. **Trace Context Propagation**: W3C trace context standard implementation
3. **Span Lifecycle Management**: Creating, annotating, and properly closing spans
4. **Sampling Strategies**: Trade-offs between observability and performance
5. **Trace Analysis**: Using traces for performance optimization and debugging

### 🏗️ **Infrastructure Orchestration**
1. **Service Mesh Fundamentals**: Consul Connect for secure service communication
2. **Secrets Management**: Vault policies, secret engines, and rotation strategies
3. **Container Orchestration**: Docker Compose and Kubernetes deployment patterns
4. **Infrastructure as Code**: Declarative configuration management

### 📊 **Observability Engineering**
1. **Three Pillars of Observability**: Logs, metrics, and traces correlation
2. **SRE Practices**: SLIs, SLOs, and error budgets implementation
3. **Alerting Strategy**: Designing effective alert rules and notification policies
4. **Dashboard Design**: Creating actionable and informative visualizations

### 🚀 **DevOps Excellence**
1. **CI/CD for Microservices**: Multi-service build and deployment pipelines
2. **GitOps Practices**: Infrastructure and application deployment automation
3. **Monitoring as Code**: Version-controlled observability configuration
4. **Incident Response**: Using observability data for rapid troubleshooting

### 🔒 **Security & Compliance**
1. **Zero Trust Architecture**: Service identity and authentication
2. **Secrets Management**: Best practices for credential handling
3. **Audit & Compliance**: Comprehensive logging and monitoring
4. **Threat Detection**: Using observability for security monitoring

### 📈 **Performance Engineering**
1. **Bottleneck Identification**: Using traces to find performance issues
2. **Capacity Planning**: Resource usage analysis and prediction
3. **Optimization Strategies**: Code and infrastructure performance tuning
4. **Load Testing**: Performance validation with observability correlation

## 🚀 **Next Steps & Advanced Topics**

### 🎯 **Immediate Next Steps**
After completing this project, you should be able to:

✅ **Design and implement** distributed tracing for any microservices architecture  
✅ **Configure and operate** a complete observability stack  
✅ **Correlate data** across logs, metrics, and traces for rapid troubleshooting  
✅ **Implement secure** service-to-service communication with HashiStack  
✅ **Build automated** CI/CD pipelines for microservices with observability validation  
✅ **Create effective** monitoring and alerting strategies  

### 🔮 **Advanced Topics for Further Learning**

#### **1. Chaos Engineering**
- Implement chaos experiments with observability validation
- Use distributed tracing to understand failure propagation
- Build resilience testing into CI/CD pipelines

#### **2. AIOps & Machine Learning**
- Anomaly detection using metrics and trace data
- Predictive alerting based on historical patterns
- Automated root cause analysis with ML

#### **3. Multi-Cloud & Edge Computing**
- Cross-cloud observability strategies
- Edge computing monitoring and tracing
- Global load balancing with observability

#### **4. Advanced Security**
- Zero Trust network architecture with observability
- Threat hunting using distributed traces
- Compliance automation with audit trails

#### **5. Platform Engineering**
- Self-service observability platforms
- Multi-tenant monitoring solutions
- Developer experience optimization

### 📚 **Recommended Resources**

#### **Books**
- "Distributed Systems Observability" by Cindy Sridharan
- "Site Reliability Engineering" by Google SRE Team
- "Building Secure & Reliable Systems" by Google

#### **Documentation**
- [OpenTelemetry Official Documentation](https://opentelemetry.io/docs/)
- [Prometheus Operator Documentation](https://prometheus-operator.dev/docs/)
- [HashiCorp Consul Documentation](https://www.consul.io/docs)
- [HashiCorp Vault Documentation](https://www.vaultproject.io/docs)

#### **Community & Conferences**
- KubeCon + CloudNativeCon
- ObservabilityCON
- HashiConf
- SREcon

This project provides a comprehensive foundation for modern observability engineering and positions you for advanced topics in distributed systems, site reliability engineering, and platform engineering.