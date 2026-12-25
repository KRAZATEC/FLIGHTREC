# 001 · One package, separate processes

Accepted for v1. API writes and queued jobs require atomicity. Use one Python package,
FastAPI, SQLAlchemy 2, Alembic and PostgreSQL for state and leased jobs. Run worker
and scheduler separately to isolate long calls. An in-memory queue loses jobs on restart.
A broker adds dual-write recovery. Accept database contention initially, monitor lease
age and claim latency. If capacity requires a broker, introduce a transactional outbox
and preserve job IDs, fencing and deduplication through migration. External execution
may repeat after a crash, even when stored slots are unique.
