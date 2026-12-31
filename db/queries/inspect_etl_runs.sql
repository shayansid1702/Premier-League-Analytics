-- Recent ETL run status, stage progress and load counts.
SELECT
    run_id,
    pipeline_name,
    status,
    current_stage,
    started_at,
    finished_at,
    extracted_count,
    transformed_count,
    accepted_count,
    rejected_count,
    critical_count,
    warning_count,
    inserted_count,
    updated_count,
    unchanged_count,
    error_message
FROM etl_run_logs
ORDER BY started_at DESC, run_id DESC
LIMIT 50;
