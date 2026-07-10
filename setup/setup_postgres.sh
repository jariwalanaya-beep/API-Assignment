#!/bin/bash
# Run this ONCE from a terminal with sudo access.
# Sets up PostgreSQL so verify_phase0.py can connect.

set -e

DB_USER="shivam"
DB_PASS="devpass"
DB_NAME="phase0_test"

echo "=== PostgreSQL Setup ==="

# Set password for the postgres superuser
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'devpass';"

# Create a named role matching your system user
sudo -u postgres psql -c "DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$DB_USER') THEN
    CREATE ROLE $DB_USER SUPERUSER LOGIN PASSWORD '$DB_PASS';
  END IF;
END \$\$;"

# Create test database
sudo -u postgres psql -c "CREATE DATABASE $DB_NAME OWNER $DB_USER;" 2>/dev/null || echo "$DB_NAME already exists"

# Switch pg_hba.conf so localhost TCP uses md5 (not peer)
PG_HBA=$(sudo -u postgres psql -t -c "SHOW hba_file;" | tr -d ' ')
echo "pg_hba.conf → $PG_HBA"

# Backup + patch: change 'scram-sha-256' → 'md5' on 127.0.0.1 lines
sudo cp "$PG_HBA" "${PG_HBA}.bak"
sudo sed -i 's/^host\s\+all\s\+all\s\+127\.0\.0\.1.*$/host all all 127.0.0.1\/32 md5/' "$PG_HBA"
sudo sed -i 's/^host\s\+all\s\+all\s\+::1.*$/host all all ::1\/128 md5/' "$PG_HBA"

sudo systemctl reload postgresql
echo ""
echo "Done. Test with:"
echo "  PGPASSWORD=devpass psql -h localhost -U $DB_USER -d $DB_NAME -c 'SELECT version();'"
