#!/bin/bash
# Generate all secrets for REGIS P2 deployment
# Run once during initial setup

set -euo pipefail

SECRETS_DIR="$(dirname "$0")/secrets"
mkdir -p "$SECRETS_DIR"
chmod 700 "$SECRETS_DIR"

echo "Generating secrets in $SECRETS_DIR"

# PostgreSQL password
if [ ! -f "$SECRETS_DIR/postgres_password.txt" ]; then
    openssl rand -base64 32 > "$SECRETS_DIR/postgres_password.txt"
    echo "Generated postgres_password.txt"
fi

# Redis password
if [ ! -f "$SECRETS_DIR/redis_password.txt" ]; then
    openssl rand -base64 32 > "$SECRETS_DIR/redis_password.txt"
    echo "Generated redis_password.txt"
fi

# JWT secret
if [ ! -f "$SECRETS_DIR/jwt_secret.txt" ]; then
    openssl rand -base64 64 > "$SECRETS_DIR/jwt_secret.txt"
    echo "Generated jwt_secret.txt"
fi

# Master key (for encryption)
if [ ! -f "$SECRETS_DIR/master_key.txt" ]; then
    openssl rand -base64 32 > "$SECRETS_DIR/master_key.txt"
    echo "Generated master_key.txt"
fi

# Grafana password
if [ ! -f "$SECRETS_DIR/grafana_password.txt" ]; then
    openssl rand -base64 16 > "$SECRETS_DIR/grafana_password.txt"
    echo "Generated grafana_password.txt"
fi

# Backup AWS credentials (user must fill in)
if [ ! -f "$SECRETS_DIR/backup_aws_access_key.txt" ]; then
    echo "YOUR_AWS_ACCESS_KEY" > "$SECRETS_DIR/backup_aws_access_key.txt"
    echo "Generated backup_aws_access_key.txt (REPLACE WITH REAL VALUE)"
fi

if [ ! -f "$SECRETS_DIR/backup_aws_secret_key.txt" ]; then
    echo "YOUR_AWS_SECRET_KEY" > "$SECRETS_DIR/backup_aws_secret_key.txt"
    echo "Generated backup_aws_secret_key.txt (REPLACE WITH REAL VALUE)"
fi

# Egress allowlist
if [ ! -f "$SECRETS_DIR/egress_allowlist.txt" ]; then
    cat > "$SECRETS_DIR/egress_allowlist.txt" <<'EOF'
# Egress allowlist for SSRF protection
# One domain per line, supports wildcards
api.openai.com
api.anthropic.com
generativelanguage.googleapis.com
*.huggingface.co
*.github.com
*.gitlab.com
registry.npmjs.org
pypi.org
raw.githubusercontent.com
EOF
    echo "Generated egress_allowlist.txt (EDIT AS NEEDED)"
fi

# Monitor password (for postgres monitoring user)
if [ ! -f "$SECRETS_DIR/monitor_password.txt" ]; then
    openssl rand -base64 16 > "$SECRETS_DIR/monitor_password.txt"
    echo "Generated monitor_password.txt"
fi

echo ""
echo "All secrets generated!"
echo "IMPORTANT: Edit these files with real values:"
echo "  - $SECRETS_DIR/backup_aws_access_key.txt"
echo "  - $SECRETS_DIR/backup_aws_secret_key.txt"
echo "  - $SECRETS_DIR/egress_allowlist.txt"
echo ""
echo "Then set proper permissions:"
echo "  chmod 600 $SECRETS_DIR/*.txt"