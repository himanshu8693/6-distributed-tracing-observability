# Troubleshooting Guide

This guide helps you diagnose and resolve common issues with the distributed tracing observability stack.

## Quick Diagnosis Commands

```bash
# Check all service health
kubectl get pods -A | grep -E "(api-service|order-service|payment-service|jaeger|prometheus|grafana)"

# View recent events
kubectl get events --sort-by=.metadata.creationTimestamp -A | tail -20

# Check service logs
kubectl logs -l app=api-service --tail=100
kubectl logs -l app=jaeger --tail=100
kubectl logs -l app=prometheus --tail=100
```

## Common Issues

### 1. Services Not Starting

#### Symptom
- Pods stuck in `Pending`, `CrashLoopBackOff`, or `ImagePullBackOff` status
- Services unable to connect to dependencies

#### Diagnosis
```bash
# Check pod status and events
kubectl describe pod <pod-name>

# Check resource limits
kubectl top pods
kubectl describe nodes

# Check image availability
kubectl describe pod <pod-name> | grep -E "(Image|Pull)"
```

#### Solutions

**Resource Issues:**
```bash
# Check cluster resources
kubectl describe nodes
kubectl get pods --all-namespaces | grep -E "(Pending|Evicted)"

# Scale down non-essential services temporarily
kubectl scale deployment <deployment-name> --replicas=0
```

**Image Pull Issues:**
```bash
# Verify image exists and registry access
docker pull your-registry/api-service:latest

# Check image pull secrets
kubectl get secrets
kubectl describe secret registry-secret
```

**Dependency Issues:**
```bash
# Check if dependencies are ready
kubectl get pods -l app=redis
kubectl get pods -l app=consul
kubectl get pods -l app=vault

# Force restart dependent services
kubectl rollout restart deployment/api-service
```

### 2. Tracing Not Working

#### Symptom
- No traces appearing in Jaeger UI
- Traces missing spans or context
- Incomplete trace propagation

#### Diagnosis
```bash
# Check Jaeger collector status
kubectl logs -l app=jaeger-collector --tail=50

# Verify OpenTelemetry instrumentation
kubectl exec -it deployment/api-service -- python -c "
from opentelemetry import trace
print('Tracer:', trace.get_tracer_provider())
"

# Check network connectivity
kubectl exec -it deployment/api-service -- nc -zv jaeger 14268
kubectl exec -it deployment/api-service -- nc -zv jaeger 6831
```

#### Solutions

**Jaeger Not Receiving Traces:**
```bash
# Check Jaeger configuration
kubectl get configmap jaeger-config -o yaml

# Verify sampling configuration
kubectl exec -it deployment/api-service -- env | grep OTEL

# Test trace export manually
kubectl exec -it deployment/api-service -- curl -X POST \
  http://jaeger:14268/api/traces \
  -H "Content-Type: application/x-thrift" \
  -d "test-trace-data"
```

**Missing Trace Context:**
```bash
# Check HTTP headers in service logs
kubectl logs -l app=api-service | grep -i "trace"

# Verify context propagation
kubectl exec -it deployment/api-service -- curl -v \
  -H "traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01" \
  http://order-service:5001/orders
```

**Incomplete Spans:**
```bash
# Check OpenTelemetry instrumentation
kubectl logs -l app=api-service | grep -i "otel\|opentelemetry"

# Verify auto-instrumentation
kubectl describe pod api-service | grep -A 10 -B 10 "opentelemetry"
```

### 3. Metrics Collection Issues

#### Symptom
- Missing metrics in Prometheus
- Grafana dashboards showing no data
- Service discovery not working

#### Diagnosis
```bash
# Check Prometheus targets
kubectl port-forward svc/prometheus 9090:9090
# Open http://localhost:9090/targets

# Check service annotations
kubectl get services -o yaml | grep -A 5 -B 5 prometheus

# Verify metrics endpoints
kubectl exec -it deployment/api-service -- curl http://localhost:5000/metrics
```

#### Solutions

**Prometheus Not Scraping Services:**
```bash
# Check service discovery configuration
kubectl get configmap prometheus-config -o yaml | grep -A 20 "kubernetes_sd_configs"

# Verify service annotations
kubectl annotate service api-service prometheus.io/scrape=true
kubectl annotate service api-service prometheus.io/port=5000
kubectl annotate service api-service prometheus.io/path=/metrics

# Reload Prometheus configuration
kubectl exec -it deployment/prometheus -- kill -HUP 1
```

**Missing Metrics in Applications:**
```bash
# Check metrics library installation
kubectl exec -it deployment/api-service -- pip list | grep prometheus

# Verify metrics endpoint
kubectl exec -it deployment/api-service -- curl -f http://localhost:5000/metrics

# Check metrics registration
kubectl logs -l app=api-service | grep -i "metric\|prometheus"
```

### 4. HashiStack Issues

#### Symptom
- Consul cluster not forming
- Vault sealed or inaccessible
- Service registration failing

#### Diagnosis
```bash
# Check Consul cluster status
kubectl exec -it deployment/consul -- consul members
kubectl exec -it deployment/consul -- consul catalog services

# Check Vault status
kubectl exec -it deployment/vault -- vault status
kubectl logs -l app=vault --tail=50

# Verify service registration
kubectl exec -it deployment/consul -- consul catalog services
```

#### Solutions

**Consul Clustering Issues:**
```bash
# Check Consul configuration
kubectl get configmap consul-config -o yaml

# Verify network connectivity between Consul pods
kubectl exec -it consul-0 -- nc -zv consul-1 8300
kubectl exec -it consul-0 -- nc -zv consul-2 8300

# Force Consul cluster recreation
kubectl delete pod -l app=consul
```

**Vault Sealed:**
```bash
# Check if Vault is sealed
kubectl exec -it deployment/vault -- vault status

# Unseal Vault (development only)
kubectl exec -it deployment/vault -- vault operator unseal <unseal-key>

# Reinitialize Vault (WARNING: destroys data)
kubectl exec -it deployment/vault -- vault operator init
```

**Service Registration Failing:**
```bash
# Check service configuration
kubectl logs -l app=api-service | grep -i consul

# Verify Consul connectivity from services
kubectl exec -it deployment/api-service -- nc -zv consul 8500

# Manual service registration test
kubectl exec -it deployment/api-service -- curl -X PUT \
  http://consul:8500/v1/agent/service/register \
  -d '{"name": "test-service", "port": 5000}'
```

### 5. Observability Stack Issues

#### Symptom
- Elasticsearch cluster unhealthy
- Kibana not loading
- Grafana dashboards broken
- Alertmanager not sending alerts

#### Diagnosis
```bash
# Check Elasticsearch cluster health
kubectl exec -it deployment/elasticsearch -- curl -X GET "localhost:9200/_cluster/health?pretty"

# Check Kibana connectivity
kubectl logs -l app=kibana --tail=50

# Verify Grafana datasources
kubectl port-forward svc/grafana 3000:3000
# Open http://localhost:3000/datasources

# Check Alertmanager configuration
kubectl logs -l app=alertmanager --tail=50
```

#### Solutions

**Elasticsearch Issues:**
```bash
# Check Elasticsearch logs
kubectl logs -l app=elasticsearch --tail=100

# Verify storage and memory
kubectl describe pod elasticsearch | grep -A 10 "Limits\|Requests"

# Clear Elasticsearch data (WARNING: destroys data)
kubectl delete pvc elasticsearch-data
kubectl rollout restart deployment/elasticsearch
```

**Kibana Connection Issues:**
```bash
# Check Kibana configuration
kubectl get configmap kibana-config -o yaml

# Verify Elasticsearch connectivity
kubectl exec -it deployment/kibana -- curl -f http://elasticsearch:9200/_cluster/health

# Reset Kibana index
kubectl exec -it deployment/elasticsearch -- curl -X DELETE "localhost:9200/.kibana*"
```

**Grafana Dashboard Issues:**
```bash
# Check Grafana datasource configuration
kubectl exec -it deployment/grafana -- curl -X GET \
  http://admin:admin@localhost:3000/api/datasources

# Verify Prometheus connectivity
kubectl exec -it deployment/grafana -- curl -f http://prometheus:9090/api/v1/status/targets

# Reload Grafana configuration
kubectl rollout restart deployment/grafana
```

### 6. Performance Issues

#### Symptom
- High latency in services
- Memory or CPU issues
- Slow trace collection

#### Diagnosis
```bash
# Check resource utilization
kubectl top pods
kubectl top nodes

# Analyze application performance
kubectl exec -it deployment/api-service -- top
kubectl exec -it deployment/api-service -- free -h

# Check trace sampling rates
kubectl logs -l app=jaeger | grep -i "sampling\|rate"
```

#### Solutions

**High Resource Usage:**
```bash
# Scale down trace sampling
kubectl set env deployment/api-service OTEL_TRACES_SAMPLER_ARG=0.1

# Increase resource limits
kubectl patch deployment api-service -p '{"spec":{"template":{"spec":{"containers":[{"name":"api-service","resources":{"limits":{"memory":"1Gi","cpu":"500m"}}}]}}}}'

# Add horizontal pod autoscaler
kubectl autoscale deployment api-service --cpu-percent=70 --min=2 --max=10
```

**Slow Trace Collection:**
```bash
# Optimize batch span processor
kubectl set env deployment/api-service OTEL_BSP_MAX_QUEUE_SIZE=2048
kubectl set env deployment/api-service OTEL_BSP_SCHEDULE_DELAY=5000

# Use async exporters
kubectl set env deployment/api-service OTEL_EXPORTER_JAEGER_AGENT_HOST=jaeger
kubectl set env deployment/api-service OTEL_EXPORTER_JAEGER_AGENT_PORT=6831
```

## Getting Help

### Enable Debug Logging
```bash
# Enable debug logging for services
kubectl set env deployment/api-service LOG_LEVEL=DEBUG

# Enable debug for OpenTelemetry
kubectl set env deployment/api-service OTEL_LOG_LEVEL=DEBUG

# Enable debug for Jaeger
kubectl set env deployment/jaeger JAEGER_AGENT_LOG_LEVEL=debug
```

### Collect Diagnostics
```bash
# Create diagnostic bundle
kubectl cluster-info dump > cluster-info.txt
kubectl get events --sort-by=.metadata.creationTimestamp -A > events.txt
kubectl logs -l app=api-service > api-service.log
kubectl logs -l app=jaeger > jaeger.log
kubectl logs -l app=prometheus > prometheus.log

# Export configurations
kubectl get configmaps -o yaml > configmaps.yaml
kubectl get secrets -o yaml > secrets.yaml
kubectl get deployments -o yaml > deployments.yaml
```

### Emergency Recovery

**Complete Stack Reset:**
```bash
# WARNING: This will destroy all data
kubectl delete namespace default
kubectl apply -f k8s-manifests/
```

**Selective Service Restart:**
```bash
# Restart just the application services
kubectl rollout restart deployment/api-service
kubectl rollout restart deployment/order-service
kubectl rollout restart deployment/payment-service
```

**Configuration Reset:**
```bash
# Reset configurations to defaults
kubectl delete configmap prometheus-config
kubectl apply -f infrastructure/observability/prometheus/

kubectl delete configmap jaeger-config  
kubectl apply -f infrastructure/tracing/jaeger/
```

For additional support, check the [DEPLOYMENT.md](DEPLOYMENT.md) and [TRACING_GUIDE.md](TRACING_GUIDE.md) documentation.