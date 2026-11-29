# ADR-005: Postgres-backed job queue

**Status:** Accepted

## Context
TESS downloads and BLS searches take 5–120 s and must not run inside a request. Redis
or Celery would be one more service for no gain at this scale.

## Decision
A Postgres `job` table (from M5). The API inserts a row and returns `202` with
`{ "job_id": "..." }`. The worker (`python -m astra_api.jobs.worker`, same image) claims
work with:

```sql
UPDATE job SET status='running', locked_at=now(), locked_by=:worker, attempts=attempts+1
WHERE id = (SELECT id FROM job WHERE status='queued' AND run_after <= now()
            ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1)
RETURNING *;
```

Handlers are idempotent; failures retry with backoff up to 3 times; a job locked for
more than 15 minutes is requeued. The frontend polls `GET /jobs/{id}` every 2 s.

## Consequences
- No extra service; jobs are visible and queryable in SQL.
- Polling, not push; SSE only if polling becomes annoying.

## Revisit when
More than ~10 jobs per second, or a need for scheduling or fan-out.
