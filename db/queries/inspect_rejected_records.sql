-- Rejected records with their critical validation reasons and raw payload.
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
    q.created_at
FROM data_quality_logs q
WHERE q.outcome = 'rejected'
ORDER BY q.created_at DESC, q.id DESC
LIMIT 200;
