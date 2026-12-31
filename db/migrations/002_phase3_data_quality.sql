-- Phase 3: ETL run logging and data-quality validation results.

CREATE TABLE IF NOT EXISTS etl_run_logs (
    run_id             VARCHAR(100) NOT NULL,
    pipeline_name      VARCHAR(50)  NOT NULL,
    status             VARCHAR(20)  NOT NULL DEFAULT 'running',
    current_stage      VARCHAR(20)  NULL,
    started_at         DATETIME(6)  NOT NULL,
    finished_at        DATETIME(6)  NULL,
    extracted_count    INT          NOT NULL DEFAULT 0,
    transformed_count  INT          NOT NULL DEFAULT 0,
    accepted_count     INT          NOT NULL DEFAULT 0,
    rejected_count     INT          NOT NULL DEFAULT 0,
    inserted_count     INT          NOT NULL DEFAULT 0,
    updated_count      INT          NOT NULL DEFAULT 0,
    unchanged_count    INT          NOT NULL DEFAULT 0,
    critical_count     INT          NOT NULL DEFAULT 0,
    warning_count      INT          NOT NULL DEFAULT 0,
    error_message      TEXT         NULL,
    updated_at         TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                                    ON UPDATE CURRENT_TIMESTAMP(6),
    PRIMARY KEY (run_id),
    KEY idx_etl_run_logs_pipeline_started (pipeline_name, started_at DESC),
    KEY idx_etl_run_logs_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS data_quality_logs (
    id             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    run_id         VARCHAR(100)    NOT NULL,
    pipeline_name  VARCHAR(50)     NOT NULL,
    target_table   VARCHAR(100)    NOT NULL,
    record_key     VARCHAR(255)    NULL,
    rule_name      VARCHAR(100)    NOT NULL,
    severity       VARCHAR(20)     NOT NULL,
    outcome        VARCHAR(20)     NOT NULL,
    message        TEXT            NOT NULL,
    raw_payload    JSON            NULL,
    created_at     TIMESTAMP(6)    NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (id),
    KEY idx_dql_run (run_id),
    KEY idx_dql_pipeline_severity (pipeline_name, severity, outcome),
    KEY idx_dql_rule (rule_name),
    KEY idx_dql_created (created_at),
    CONSTRAINT fk_data_quality_logs_run
        FOREIGN KEY (run_id) REFERENCES etl_run_logs (run_id)
        ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
