
-- Paris Bike Flow
-- Migration 001: Create migration tracking table
-- Purpose: Track applied database migrations

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(50) PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE schema_migrations IS
    'Tracks database migrations applied to Paris Bike Flow';

COMMENT ON COLUMN schema_migrations.version IS
    'Unique migration version identifier';

COMMENT ON COLUMN schema_migrations.description IS
    'Description of the database migration';

COMMENT ON COLUMN schema_migrations.applied_at IS
    'Timestamp when the migration was applied';
