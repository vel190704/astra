# ADR-004: Internal time is UTC; local time only at the UI edge

**Status:** Accepted

## Context
Mixing time zones in storage and computation causes a whole class of bugs. IST has no
DST, but other saved locations will.

## Decision
- The database stores every timestamp as `timestamptz` in UTC.
- Inside Skyfield, time is TT/TDB as Skyfield requires.
- API input and output are ISO-8601 UTC with `Z` (e.g. `2026-11-29T14:30:00Z`).
- Conversion to local time happens only in the UI, using the location's IANA zone
  (`Asia/Kolkata`, i.e. IST, for Chennai).

## Consequences
- The backend never handles local time or DST.
- The UI must know each location's IANA zone (stored as `location.tz`).

## Revisit when
Never.
