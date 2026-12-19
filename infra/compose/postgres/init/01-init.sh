#!/bin/bash
# PostgreSQL initialization script for REGIS
# Runs on first container startup

set -euo pipefail

# Create extensions
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
    CREATE EXTENSION IF NOT EXISTS "pgcrypto";
    CREATE EXTENSION IF NOT EXISTS "vector";
    CREATE EXTENSION IF NOT EXISTS "pg_stat_statements";
EOSQL

# Create read-only user for monitoring
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'regis_monitor') THEN
            CREATE ROLE regis_monitor WITH LOGIN PASSWORD '${MONITOR_PASSWORD:-monitor_pass}';
        END IF;
    END
    \$\$;
    GRANT pg_monitor TO regis_monitor;
    GRANT SELECT ON ALL TABLES IN SCHEMA public TO regis_monitor;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO regis_monitor;
EOSQL

# Configure pg_stat_statements
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    ALTER SYSTEM SET pg_stat_statements.track = 'all';
    ALTER SYSTEM SET pg_stat_statements.max = 10000;
    ALTER SYSTEM SET pg_stat_statements.track_utility = off;
    SELECT pg_reload_conf();
EOSQL

echo "PostgreSQL initialization complete"