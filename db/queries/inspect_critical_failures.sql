-- Critical validation issues and failed pipeline runs.
SELECT
    q.run_id,
    q.pipeline_name,
    q.target_table,
    q.record_key,
    q.rule_name,
    q.severity,
    q.outcome,
    q.message,
    q.raw_payload,
    q.created_at,
    r.status AS run_status,
    r.error_message
FROM data_quality_logs q
JOIN etl_run_logs r ON r.run_id = q.run_id
WHERE q.severity = 'critical'
   OR q.outcome = 'failed'
   OR r.status = 'failed'
ORDER BY q.created_at DESC, q.id DESC
LIMIT 200;
