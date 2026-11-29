# ADR-008: OpenAPI is the contract; TypeScript types are generated

**Status:** Accepted

## Context
Frontend and backend are developed together by one person and can drift silently.

## Decision
The REST API under `/api/v1` is defined by Pydantic schemas and exposed at
`/openapi.json`. The frontend's types (`src/api/schema.d.ts`) are generated with
`openapi-typescript` and used through `openapi-fetch`. `make types` regenerates the file;
CI fails if the generated file differs from the committed one.

## Consequences
- Contract changes surface as TypeScript compile errors.
- Schema changes require regenerating and committing the client.

## Revisit when
Never.
