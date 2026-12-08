#!/bin/sh
# Restore into a NEW empty database, never the live database.
set -eu
: "${ATLAS_RESTORE_DSN:?new empty target required}"
: "${1:?backup path required}"
pg_restore --exit-on-error --no-owner --dbname="$ATLAS_RESTORE_DSN" "$1"
