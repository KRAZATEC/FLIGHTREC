# Implementation status · local candidate 0.0.0

Phases 0–8 have local implementations and review evidence. **Production release
is blocked.** Start with the [current release checklist](status/production-acceptance.md),
[fresh held-out evaluation](research/validation-v2.md) and [traceability](traceability.md).

Migration 0005 supports the project-scoped simulator, immutable approved
baselines, candidate comparisons, evidence, incident workflow, schedules
and tombstone-controlled payload removal. The [dashboard and CLI](api/investigations.md)
share the [API](api/openapi.json). The [operator guide](operations.md)
describes startup and recovery. Live providers, raw storage, deployment
and publication remain off. No hidden provider change can be inferred.

## Review history

- [Foundation](status/phase-0.md), [kernel](status/phase-1.md) and
  [development sensitivity](status/phase-1-sensitivity.md)
- [Persistence](status/phase-2.md) and [execution](status/phase-3.md)
- [Policy](status/phase-4.md), [investigation](status/phase-5.md) and
  [dashboard](status/phase-6.md)
- [Operations](status/phase-7.md), [release](status/phase-8.md) and
  [owner decisions](adrs/007-release.md)
