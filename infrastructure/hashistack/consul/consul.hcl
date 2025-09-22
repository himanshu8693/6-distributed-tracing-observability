# Consul Configuration for Service Discovery and Mesh
datacenter = "dc1"
data_dir = "/opt/consul/data"
log_level = "INFO"
server = true
bootstrap_expect = 1

# Bind addresses
bind_addr = "0.0.0.0"
client_addr = "0.0.0.0"

# Enable service mesh
connect {
  enabled = true
}

# Ports configuration
ports {
  grpc = 8502
  http = 8500
  dns = 8600
}

# Enable UI
ui_config {
  enabled = true
}

# Health checks
health_check_critical_timeout = "30s"

# Service registration
services {
  name = "api-service"
  id = "api-service-1"
  port = 5000
  tags = ["api", "python", "flask"]
  
  check {
    http = "http://api-service:5000/health"
    interval = "10s"
    timeout = "3s"
  }
  
  connect {
    sidecar_service {
      proxy {
        upstreams {
          destination_name = "redis"
          local_bind_port = 6379
        }
      }
    }
  }
}

services {
  name = "frontend-service"
  id = "frontend-service-1"
  port = 5001
  tags = ["frontend", "python", "flask"]
  
  check {
    http = "http://frontend-service:5001/health"
    interval = "10s"
    timeout = "3s"
  }
  
  connect {
    sidecar_service {
      proxy {
        upstreams {
          destination_name = "api-service"
          local_bind_port = 5000
        }
      }
    }
  }
}

# Vault integration
vault {
  address = "http://vault:8200"
  token = "vault-dev-token"
  
  ca_file = "/vault/config/ca.pem"
  cert_file = "/vault/config/cert.pem"
  key_file = "/vault/config/key.pem"
}