# Phase 6 · Dashboard

Local React, Vite, strict TypeScript and Tailwind implementation. No saved
bearers, real project API data, project switcher and permission-aware actions.
See [walkthrough](../api/investigations.md) and [command results](phase-8.md).

UX-01 through UX-04 cover recent project activity, status distinctions,
immutable configuration history, suite JSON import, run preview and progress,
snapshot approval, compatibility, uncertainty, operational signals, incident
paths, accessible dependency table, exports, schedules and settings.
Lists use bounded recent pages. The API supports deeper pagination.
The client relies on the typed API and content type checks, without generated
runtime validation of every response field.

UX-05. Playwright used real Chromium with PostgreSQL and the API, completed
the two additional browser runs, approved a replacement, reported a critical
block, downloaded a case and exercised viewer and invalid-session states.
The first browser test passed in 2.0 minutes. Visually inspected the desktop
overview and 390-pixel incident screen under benchmark/results. Improved
narrow navigation to expose more than the first few links. No accessibility
certification or cross-browser support claim.
