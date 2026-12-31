-- Manual rollback for Phase 3 migration 002.
-- Make a backup first. Removes run and validation logs.

DROP TABLE IF EXISTS data_quality_logs;
DROP TABLE IF EXISTS etl_run_logs;

DELETE FROM schema_migrations WHERE version = '002_phase3_data_quality';
