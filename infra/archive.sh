#!/bin/bash
# Use a dedicated backup account with a protected libpq service and passfile.
set -euo pipefail
umask 077
[[ $# == 3 && -n ${PGSERVICE:-} && -n ${PGSERVICEFILE:-} && -n ${PGPASSFILE:-} ]] || exit 64
export PGSSLMODE=verify-full
unset PGPASSWORD
[[ -r "$PGSERVICEFILE" && -r "$PGPASSFILE" && -r "$1" && -d "$2" && -d "$3" ]] || exit 64
[[ "$(realpath "$2")" != "$(realpath "$3")" ]] || exit 64
# Writers must be stopped. The operator provisions the two destinations separately.
name="flightrec-$(date -u +%Y%m%dT%H%M%SZ)-$(openssl rand -hex 8)"
cipher=$(mktemp "$2/.incomplete.XXXXXXXX")
trap 'rm -f -- "$cipher"' EXIT
proof=$(mktemp "$3/.incomplete.XXXXXXXX")
trap 'rm -f -- "$cipher" "$proof"' EXIT
heads() {
  psql -XqAt -v ON_ERROR_STOP=1 -c "SELECT DISTINCT ON (project_id) project_id,seq,digest FROM ledger ORDER BY project_id,seq DESC"
}
before=$(heads)
pg_dump --no-password -Fc --no-owner --no-acl --exclude-table-data=public.tokens |
  openssl cms -encrypt -binary -stream -aes-256-gcm -outform DER -out "$cipher" -recip "$1" -keyopt rsa_padding_mode:oaep
after=$(heads)
[[ "$before" == "$after" ]] || exit 65
digest=$(sha256sum < "$cipher" | cut -d' ' -f1)
printf '%s\n%s\n' "$digest" "$before" > "$proof"
ln "$cipher" "$2/$name.cms"
ln "$proof" "$3/$name.heads"
printf '%s\n' "$name"
