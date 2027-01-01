#!/usr/bin/env bash
# Copy the live database (alonovo_prod) over the dev database (alonovo_dev), both on VM 100.
# New data is imported into prod (weekly imports on VM 406); dev is a copy, refreshed with this script.
# Experiments on VM 200 may write to dev in between; this script replaces them.
# Run from any Alonovo checkout whose backend/.env has the alonovo DB user: deploy/sync-dev-from-prod.sh
set -euo pipefail

SOURCE_DB=alonovo_prod
TARGET_DB=alonovo_dev
ENV_FILE="$(cd "$(dirname "$0")/.." && pwd)/backend/.env"

[ -r "$ENV_FILE" ] || { echo "Cannot read $ENV_FILE" >&2; exit 1; }
eval "$(grep -E '^DB_(HOST|USER|PASSWORD)=' "$ENV_FILE")"
export PGPASSWORD="$DB_PASSWORD"

dump="$(mktemp --suffix=.dump)"
trap 'rm -f "$dump"' EXIT

pg_dump -h "$DB_HOST" -U "$DB_USER" -Fc -d "$SOURCE_DB" -f "$dump"
pg_restore -h "$DB_HOST" -U "$DB_USER" -d "$TARGET_DB" --clean --if-exists --no-owner --no-acl --single-transaction "$dump"

count() { psql -h "$DB_HOST" -U "$DB_USER" -d "$1" -Atc 'select count(*) from core_claim'; }
echo "claims: $SOURCE_DB $(count "$SOURCE_DB"), $TARGET_DB $(count "$TARGET_DB")"
