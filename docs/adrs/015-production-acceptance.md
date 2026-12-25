# ADR 015 · Production acceptance and recovery custody

Use the same HTTPS proxy policy during the isolated CI drill and host
acceptance. Only the approved same-origin browser or an authenticated client
without Origin can reach writes. Forward only required request headers.
Keep database migration credentials separate from runtime credentials.

Use the system OpenSSL CMS implementation with AES-256-GCM and RSA-OAEP
to encrypt a streamed custom PostgreSQL dump. Exclude bearer token records.
The separately protected checkpoint manifest is required for recovery.
The scripts assume immutable trusted input and managed destinations.
An empty quarantine database and an authenticated decrypt before pg_restore
limit accidental overwrite and partial recovery. Preserve withdrawal records.

A local pass cannot approve the target host, prove separate custody or
replace a reviewer. Hosted CI and independent approval must refer to the
same immutable revision. See [operator procedures](../operations.md).

Use the same read-only workflow for pushes, pull requests and manual reruns.
Record the run URL and commit together. A green branch badge can move when
another revision lands.
