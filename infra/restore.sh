#!/bin/bash
# Run only on a recovery host using a dedicated empty database and private tmpfs.
set -euo pipefail
umask 077
[[ $# == 4 && -n ${PGSERVICE:-} && -n ${PGSERVICEFILE:-} && -n ${PGPASSFILE:-} ]] || exit 64
export PGSSLMODE=verify-full
unset PGPASSWORD
[[ -r "$1" && -r "$2" && -r "$3" && -r "$4" && -d /dev/shm ]] || exit 64
digest=$(sha256sum < "$1" | cut -d' ' -f1)
[[ "$digest" == "$(head -n1 "$2")" ]] || exit 65
sql() { psql -XqAt -v ON_ERROR_STOP=1 -c "$1"; }
[[ "$(sql 'SELECT current_database()')" == flightrec_recovery_* ]] || exit 66
[[ "$(sql "SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace")" == 0 ]] || exit 66
dump=$(mktemp /dev/shm/flightrec.XXXXXXXX)
trap 'rm -f -- "$dump"' EXIT
openssl cms -decrypt -binary -inform DER -in "$1" -recip "$3" -inkey "$4" -out "$dump"
pg_restore --no-password --single-transaction --exit-on-error --no-owner --no-acl --dbname="service=$PGSERVICE" "$dump"
[[ "$(sql 'SELECT count(*) FROM tokens')" == 0 ]] || exit 67
[[ "$(sql "SELECT DISTINCT ON (project_id) project_id,seq,digest FROM ledger ORDER BY project_id,seq DESC")" == "$(tail -n +2 "$2")" ]] || exit 67
echo 'Restored in quarantine. Reapply withdrawals and verify evidence before any access.'
