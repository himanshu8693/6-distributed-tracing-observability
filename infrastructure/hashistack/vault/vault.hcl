storage "file" {
  path = "/vault/data"
}

listener "tcp" {
  address = "0.0.0.0:8200"
  tls_disable = "true"
}

# Development settings (for production, enable TLS and use proper auth)
api_addr = "http://0.0.0.0:8200"
cluster_addr = "http://0.0.0.0:8201"

# Enable UI
ui = true

# Log level
log_level = "INFO"

# Disable mlock for development
disable_mlock = true

# Consul integration for service discovery
service_registration "consul" {
  address = "consul:8500"
  service = "vault"
  service_tags = "vault,secrets"
  
  check_timeout = "5s"
  address = "vault:8200"
  scheme = "http"
}

# Default lease TTL
default_lease_ttl = "168h"
max_lease_ttl = "720h"

# Plugin directory
plugin_directory = "/vault/plugins"