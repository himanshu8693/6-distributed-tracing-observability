# Deployment Guide

This guide covers the deployment of the distributed tracing observability stack using Kubernetes and the HashiStack (Consul + Vault).

## Prerequisites

- Kubernetes cluster (1.24+)
- kubectl configured
- Helm 3.x installed
- Docker registry access
- At least 8GB RAM and 10GB free disk space

## Infrastructure Components

### 1. HashiStack Deployment

#### Deploy Consul

```bash
# Add HashiCorp Helm repository
helm repo add hashicorp https://helm.releases.hashicorp.com
helm repo update

# Install Consul with service mesh
helm install consul hashicorp/consul \
  --set global.name=consul \
  --set global.datacenter=dc1 \
  --set global.image="consul:1.17" \
  --set connectInject.enabled=true \
  --set controller.enabled=true \
  --set ui.enabled=true \
  --set ui.service.type=LoadBalancer

# Wait for Consul to be ready
kubectl wait --for=condition=ready pod -l app=consul --timeout=300s
```

#### Deploy Vault

```bash
# Install Vault
helm install vault hashicorp/vault \
  --set server.dev.enabled=true \
  --set ui.enabled=true \
  --set ui.serviceType=LoadBalancer \
  --set injector.enabled=true

# Initialize Vault (development mode)
kubectl exec vault-0 -- vault operator init -key-shares=1 -key-threshold=1

# Configure Vault secrets
kubectl exec vault-0 -- sh /vault/config/init-vault.sh
```

### 2. Observability Stack

#### Deploy Elasticsearch, Fluentd, Kibana (EFK)

```bash
# Deploy Elasticsearch
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: elasticsearch
spec:
  replicas: 1
  selector:
    matchLabels:
      app: elasticsearch
  template:
    metadata:
      labels:
        app: elasticsearch
    spec:
      containers:
      - name: elasticsearch
        image: elasticsearch:8.11.0
        env:
        - name: discovery.type
          value: single-node
        - name: xpack.security.enabled
          value: "false"
        ports:
        - containerPort: 9200
        volumeMounts:
        - name: es-config
          mountPath: /usr/share/elasticsearch/config/elasticsearch.yml
          subPath: elasticsearch.yml
      volumes:
      - name: es-config
        configMap:
          name: elasticsearch-config
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: elasticsearch-config
data:
  elasticsearch.yml: |
$(cat infrastructure/observability/efk/elasticsearch.yml | sed 's/^/    /')
EOF

# Deploy Fluentd
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: fluentd
spec:
  selector:
    matchLabels:
      app: fluentd
  template:
    metadata:
      labels:
        app: fluentd
    spec:
      containers:
      - name: fluentd
        image: fluent/fluentd-kubernetes-daemonset:v1-debian-elasticsearch
        env:
        - name: FLUENT_ELASTICSEARCH_HOST
          value: "elasticsearch"
        - name: FLUENT_ELASTICSEARCH_PORT
          value: "9200"
        volumeMounts:
        - name: fluentd-config
          mountPath: /fluentd/etc/fluent.conf
          subPath: fluent.conf
      volumes:
      - name: fluentd-config
        configMap:
          name: fluentd-config
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: fluentd-config
data:
  fluent.conf: |
$(cat infrastructure/observability/efk/fluentd.conf | sed 's/^/    /')
EOF

# Deploy Kibana
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kibana
spec:
  replicas: 1
  selector:
    matchLabels:
      app: kibana
  template:
    metadata:
      labels:
        app: kibana
    spec:
      containers:
      - name: kibana
        image: kibana:8.11.0
        ports:
        - containerPort: 5601
        volumeMounts:
        - name: kibana-config
          mountPath: /usr/share/kibana/config/kibana.yml
          subPath: kibana.yml
      volumes:
      - name: kibana-config
        configMap:
          name: kibana-config
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: kibana-config
data:
  kibana.yml: |
$(cat infrastructure/observability/efk/kibana.yml | sed 's/^/    /')
EOF
```

#### Deploy Prometheus, Grafana, Alertmanager

```bash
# Add Prometheus Helm repository
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

# Install Prometheus stack
helm install prometheus prometheus-community/kube-prometheus-stack \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
  --set prometheus.prometheusSpec.podMonitorSelectorNilUsesHelmValues=false \
  --set grafana.adminPassword=admin \
  --values - <<EOF
prometheus:
  prometheusSpec:
    additionalScrapeConfigs: |
$(cat infrastructure/observability/prometheus/prometheus.yml | grep -A 1000 "scrape_configs:" | sed 's/^/      /')

alertmanager:
  config:
$(cat infrastructure/observability/alertmanager/alertmanager.yml | sed 's/^/    /')

grafana:
  sidecar:
    datasources:
      enabled: true
  additionalDataSources:
$(cat infrastructure/observability/grafana/datasources.json | sed 's/^/    /')
EOF
```

### 3. Tracing Infrastructure

#### Deploy Jaeger

```bash
# Add Jaeger Operator
kubectl create namespace observability
kubectl apply -f https://github.com/jaegertracing/jaeger-operator/releases/download/v1.51.0/jaeger-operator.yaml -n observability

# Deploy Jaeger instance
kubectl apply -f - <<EOF
apiVersion: jaegertracing.io/v1
kind: Jaeger
metadata:
  name: jaeger
  namespace: default
spec:
  strategy: allInOne
  allInOne:
    image: jaegertracing/all-in-one:1.51
    options:
      es.server-urls: http://elasticsearch:9200
      es.index-prefix: jaeger
  storage:
    type: elasticsearch
    options:
      es:
        server-urls: http://elasticsearch:9200
        index-prefix: jaeger
  ui:
    options:
      tracking:
        gaID: UA-000000-2
EOF
```

## Application Deployment

### 1. Build and Push Images

```bash
# Build and push API service
cd services/api-service
docker build -t your-registry/api-service:latest .
docker push your-registry/api-service:latest

# Build and push Frontend service
cd ../frontend-service
docker build -t your-registry/frontend-service:latest .
docker push your-registry/frontend-service:latest
```

### 2. Deploy Services

```bash
# Deploy Redis
kubectl apply -f k8s-manifests/redis/

# Deploy API Service
kubectl apply -f k8s-manifests/api-service/

# Deploy Frontend Service
kubectl apply -f k8s-manifests/frontend-service/
```

### 3. Verify Deployment

```bash
# Check all pods
kubectl get pods

# Check services
kubectl get svc

# Check ingress
kubectl get ingress

# Test application
kubectl port-forward svc/frontend-service 8080:80
curl http://localhost:8080/health
```

## Access URLs

After deployment, access these services:

- **Frontend Application**: http://frontend.yourdomain.com (or kubectl port-forward)
- **Grafana**: http://grafana.yourdomain.com (admin/admin)
- **Prometheus**: http://prometheus.yourdomain.com
- **Jaeger UI**: http://jaeger.yourdomain.com
- **Kibana**: http://kibana.yourdomain.com
- **Consul UI**: http://consul.yourdomain.com
- **Vault UI**: http://vault.yourdomain.com

## Monitoring Health

```bash
# Check application health
kubectl exec -it deployment/api-service -- curl localhost:5000/health
kubectl exec -it deployment/frontend-service -- curl localhost:5001/health

# Check HashiStack
kubectl exec -it consul-0 -- consul members
kubectl exec -it vault-0 -- vault status

# Check observability stack
kubectl logs -l app=prometheus
kubectl logs -l app=grafana
kubectl logs -l app=jaeger
```

## Scaling

```bash
# Scale API service
kubectl scale deployment api-service --replicas=5

# Check HPA
kubectl get hpa

# Test autoscaling
kubectl run -i --tty load-generator --rm --image=busybox --restart=Never -- /bin/sh
# Inside the pod:
while true; do wget -q -O- http://api-service:5000/api/data; done
```

## Backup and Recovery

### Database Backup

```bash
# Redis backup
kubectl exec redis-0 -- redis-cli SAVE
kubectl cp redis-0:/data/dump.rdb ./redis-backup-$(date +%Y%m%d).rdb

# Elasticsearch backup
kubectl exec elasticsearch-0 -- curl -X PUT "localhost:9200/_snapshot/backup/snapshot_$(date +%Y%m%d)"
```

### Configuration Backup

```bash
# Backup Consul data
kubectl exec consul-0 -- consul snapshot save backup.snap
kubectl cp consul-0:/backup.snap ./consul-backup-$(date +%Y%m%d).snap

# Backup Vault data
kubectl exec vault-0 -- vault operator raft snapshot save backup.snap
kubectl cp vault-0:/backup.snap ./vault-backup-$(date +%Y%m%d).snap
```

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common issues and solutions.

## Security Considerations

1. **Enable TLS**: Configure TLS for all services in production
2. **Secrets Management**: Use Vault for all sensitive data
3. **Network Policies**: Implement strict network policies
4. **RBAC**: Configure proper Kubernetes RBAC
5. **Image Security**: Use signed images and vulnerability scanning
6. **Monitoring**: Set up comprehensive alerting for security events