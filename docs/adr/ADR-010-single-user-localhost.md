# ADR-010: Single user, no auth, bound to 127.0.0.1

**Status:** Accepted

## Context
ASTRA is a personal, local-first tool. User accounts and authentication are listed as
non-goals until v1.0.

## Decision
No authentication. The app binds to localhost (127.0.0.1) only.

## Consequences
- No auth code, sessions or user tables.
- The app must not be exposed beyond the laptop while this ADR stands.

## Revisit when
You expose it beyond your laptop.
