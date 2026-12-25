# Phase 0 report · 2026-12-24

**PASS locally · owner review pending.** Initial uncommitted main working tree.
Empty workspace at inspection, no existing instructions, no Git metadata. Initialized
local Git only. Copied both supplied Markdown documents into docs/spec and compared
SHA-256 against the originals. Read both before implementation.

## Delivered tree

```text
README.md  AGENTS.md  SECURITY.md  CHANGELOG.md
.env.example  .gitignore  .gitattributes  .dockerignore
.github/workflows/ci.yml
backend/
  .python-version  pyproject.toml  uv.lock  check.py
  flightrec/{__init__.py,__main__.py,py.typed}
  tests/unit/test_foundation.py
infra/Dockerfile.check
docs/
  spec/ (both original documents)
  architecture/{overview,schemas}.md
  adrs/ (001–007)
  security/threat-model.md
  research/{protocol,related-work}.md
  implementation-status.md  traceability.md  status/phase-0.md
```

Windows x64, Git 2.51.0.windows.1, uv 0.9.2, managed CPython 3.12.12,
Docker client 29.7.2, Compose 5.4.0. Node 22.20.0 unused. No python, py or psql
on initial PATH. No runtime dependencies yet. The lock pins pytest 9.2.0,
pytest-socket 0.8.1, mypy 2.5.0, Ruff 0.17.8, uv_build 0.9.2 and transitives.

## Acceptance review

- FND-01 passed. Fresh installation, isolated import and installed wheel worked.
  Wheel inspection found package code, typing marker and distribution metadata only.
- FND-02 passed locally. Reviewed strict validation, no settings echoed on rejection,
  exact safe environment example, socket guard, locked setup and non-root networkless
  test job. Network is needed for cold tool downloads. Hosted Actions has not run.
- FND-03 design reviewed against blueprint §§8 and 15. Protocol separates oracle,
  seeds, denominators and errors. Related work records primary links and limits.
  No simulation or benchmark measurements.
- FND-04 design reviewed. [Processes](../adrs/001-processes.md),
  [offline experiments](../adrs/002-offline.md), [comparability](../adrs/003-comparison.md),
  [egress](../adrs/004-egress.md), [authorization](../adrs/005-projects.md),
  [evidence](../adrs/006-evidence.md) and [deployment](../adrs/007-release.md).
  No license assumed. Production controls remain design requirements.

## Validation record

PowerShell, local tool directories per [README](../../README.md). Run Python commands
from backend. Initial uv lock and sync fetched dependencies. Final review set
`$env:UV_PROJECT_ENVIRONMENT='.venv-review'` for a fresh cached installation.

| Command | Exit | Observed |
|---|---:|---|
| uv python install 3.12 --no-bin | 0 | 3.12.12 after retry with download access |
| uv lock | 0 | 16 packages including local package |
| uv sync --locked | 0 | New .venv installed 16 |
| uv lock --check --offline | 0 | 16 resolved |
| uv sync --locked --offline | 0 | New .venv-review installed 16 |
| .venv-review/Scripts/python check.py | 0 | Smoke, Ruff lint clean, 4 formatted, strict mypy clean on 4 files, 10 passed in 0.10s |
| .venv-review/Scripts/python -Im pytest tests/unit -q | 0 | 10 passed in 0.15s |
| uv build --offline --no-build-isolation | 0 | sdist and wheel built |
| uv venv --offline .venv-wheel | 0 | Clean environment |
| uv pip install --offline --python .venv-wheel/Scripts/python.exe dist/flightrec-0.0.0-py3-none-any.whl | 0 | Installed only flightrec |
| .venv-wheel/Scripts/python -Im flightrec | 0 | Output below |
| docker build -f infra/Dockerfile.check -t flightrec-check . | 1 | Engine initially unavailable, then local pytest cache access denied |
| docker build -f .uv-cache/check-context/infra/Dockerfile.check -t flightrec-check .uv-cache/check-context | 0 | Clean source inputs, pinned Linux image |
| docker run --rm --network none flightrec-check | 0 | Smoke, lint, format, types passed, 10 passed in 0.21s |

```text
flightrec 0.0.0 | dev | external providers, scheduling and raw storage off
```

First pytest run exited 1 with 9 passes and one failure. The socket guard emitted a
warning before its exception. The regression test now requires both without relaxing
warnings elsewhere. Docker Desktop started via `docker desktop start --timeout 90`.
This workspace's generated pytest cache was inaccessible to the Docker client even
with ignore rules. Use the following from the root to reproduce the successful build
with only the Phase 0 inputs in a new directory, then run the last two table commands.

```powershell
$context = '.uv-cache/check-context'
$files = @('.dockerignore','.env.example','infra/Dockerfile.check',
  'backend/.python-version','backend/uv.lock','backend/pyproject.toml',
  'backend/check.py','backend/flightrec/__init__.py','backend/flightrec/__main__.py',
  'backend/flightrec/py.typed','backend/tests/unit/test_foundation.py')
foreach ($file in $files) {
  New-Item -ItemType Directory -Path (Split-Path "$context/$file") -Force | Out-Null
  Copy-Item -LiteralPath $file -Destination "$context/$file"
}
```

## Remaining risks and handoff

Local Docker context issue is nonblocking with the clean copy. Hosted CI is unverified
because nothing was pushed. Database, provider, application, browser, release scans,
performance and recovery tests are outside this phase. No production readiness claim.
Follow README for direct verification. The test container removes itself. The local
image and ignored tool caches remain for reuse. Review [owner choices](../adrs/007-release.md)
and protocol before authorizing Phase 1. No further implementation initiated.
