#!/bin/bash
# Deliberately limited to the test database in the disposable Compose stack.
set -euo pipefail
umask 077
[[ "$POSTGRES_DB" == assurance && "$POSTGRES_USER" == fixture_owner ]]
cd /keys
mkdir vault reviewer
export PGSERVICEFILE=/keys/services PGPASSFILE=/keys/pass PGSERVICE=fixture
printf 'database:5432:*:fixture_owner:%s\n' "$POSTGRES_PASSWORD" > pass
unset POSTGRES_PASSWORD
for db in assurance flightrec_recovery_demo; do
  label=fixture
  if [[ "$db" != assurance ]]; then label=recovery; fi
  printf '[%s]\nhost=database\ndbname=%s\nuser=fixture_owner\nsslmode=verify-full\nsslrootcert=/keys/cert\n' "$label" "$db" >> services
done
openssl req -x509 -newkey rsa:3072 -nodes -days 1 -subj /CN=fixture-custodian \
  -keyout recovery.key -out recovery.crt 2>/dev/null
q() { psql -XqAt -v ON_ERROR_STOP=1 -c "$1"; }
[[ "$(q 'select count(*) from tokens')" -gt 0 ]]
[[ "$(q 'select count(*) from ledger')" -gt 0 ]]
started=$SECONDS
id=$(bash /archive.sh recovery.crt vault reviewer)
echo "Encrypted backup seconds $((SECONDS-started))"
q 'create database flightrec_recovery_demo'
export PGSERVICE=recovery
restore() { bash /restore.sh "$1" "reviewer/$id.heads" recovery.crt recovery.key; }
head -c 100 "vault/$id.cms" > truncated
if restore truncated; then exit 1; else [[ $? == 65 ]]; fi
started=$SECONDS
restore "vault/$id.cms"
echo "Verified restore seconds $((SECONDS-started))"
if restore "vault/$id.cms"; then exit 1; else [[ $? == 66 ]]; fi
[[ "$(q "select count(*) from observations where payload='{}'")" == 1 ]]
[[ "$(q "select count(*) from feature_results where payload='{}'")" == 1 ]]
[[ "$(q 'select count(*) from tombstones')" == 1 ]]
echo 'Corruption and overwrite refused, withdrawal preserved, tokens excluded.'
