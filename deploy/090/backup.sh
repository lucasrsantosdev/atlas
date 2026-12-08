#!/bin/sh
# Run against a stopped/quiesced application; only PostgreSQL is covered here.
set -eu
umask 077
: "${ATLAS_POSTGRES_DSN:?required}"
: "${1:?output path required}"
pg_dump --format=custom --file="$1" "$ATLAS_POSTGRES_DSN"
pg_restore --list "$1" >/dev/null
