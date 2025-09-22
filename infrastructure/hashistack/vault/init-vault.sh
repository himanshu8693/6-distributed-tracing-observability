#!/bin/bash
# Vault initialization and secret setup script

set -e

echo "Waiting for Vault to be ready..."
until curl -s http://localhost:8200/v1/sys/health > /dev/null; do
  echo "Waiting for Vault..."
  sleep 2
done

echo "Initializing Vault..."
vault operator init -key-shares=1 -key-threshold=1 > /vault/init-keys.txt

# Extract root token and unseal key
export VAULT_UNSEAL_KEY=$(grep 'Unseal Key 1:' /vault/init-keys.txt | awk '{print $NF}')
export VAULT_ROOT_TOKEN=$(grep 'Initial Root Token:' /vault/init-keys.txt | awk '{print $NF}')

echo "Unsealing Vault..."
vault operator unseal $VAULT_UNSEAL_KEY

echo "Authenticating with Vault..."
vault auth $VAULT_ROOT_TOKEN

echo "Enabling kv secrets engine..."
vault secrets enable -path=secret kv-v2

echo "Creating application secrets..."
vault kv put secret/api-service \
  database_url="postgresql://user:pass@postgres:5432/app" \
  redis_url="redis://redis:6379/0" \
  secret_key="dev-secret-key-change-in-production" \
  jwt_secret="jwt-secret-key-change-in-production"

vault kv put secret/frontend-service \
  api_service_url="http://api-service:5000" \
  session_secret="session-secret-key-change-in-production"

echo "Creating database dynamic secrets..."
vault secrets enable database

vault write database/config/postgresql \
  plugin_name=postgresql-database-plugin \
  connection_url="postgresql://{{username}}:{{password}}@postgres:5432/app?sslmode=disable" \
  allowed_roles="readonly,readwrite" \
  username="admin" \
  password="admin"

vault write database/roles/readonly \
  db_name=postgresql \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}'; GRANT SELECT ON ALL TABLES IN SCHEMA public TO \"{{name}}\";" \
  default_ttl="1h" \
  max_ttl="24h"

vault write database/roles/readwrite \
  db_name=postgresql \
  creation_statements="CREATE ROLE \"{{name}}\" WITH LOGIN PASSWORD '{{password}}' VALID UNTIL '{{expiration}}'; GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO \"{{name}}\";" \
  default_ttl="1h" \
  max_ttl="24h"

echo "Setting up policies..."
vault policy write api-service-policy - <<EOF
path "secret/data/api-service" {
  capabilities = ["read"]
}
path "database/creds/readwrite" {
  capabilities = ["read"]
}
EOF

vault policy write frontend-service-policy - <<EOF
path "secret/data/frontend-service" {
  capabilities = ["read"]
}
EOF

echo "Creating service auth roles..."
vault auth enable kubernetes

vault write auth/kubernetes/config \
  token_reviewer_jwt="$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" \
  kubernetes_host=https://${KUBERNETES_PORT_443_TCP_ADDR}:443 \
  kubernetes_ca_cert=@/var/run/secrets/kubernetes.io/serviceaccount/ca.crt

vault write auth/kubernetes/role/api-service \
  bound_service_account_names=api-service \
  bound_service_account_namespaces=default \
  policies=api-service-policy \
  ttl=1h

vault write auth/kubernetes/role/frontend-service \
  bound_service_account_names=frontend-service \
  bound_service_account_namespaces=default \
  policies=frontend-service-policy \
  ttl=1h

echo "Vault setup completed successfully!"
echo "Root token: $VAULT_ROOT_TOKEN"
echo "Unseal key: $VAULT_UNSEAL_KEY"