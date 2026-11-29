-- Runs once, on first initialisation of the volume. The test database is separate from dev data.
-- pg_trgm itself is created by the first Alembic migration so CI service databases get it too.
CREATE DATABASE astra_test OWNER astra;
