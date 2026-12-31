-- Per-run validation summary joined with execution status.
SELECT
    r.run_id,
    r.pipeline_name,
    r.status,
    r.current_stage,
    r.accepted_count,
    r.rejected_count,
    r.warning_count,
    r.critical_count,
    COUNT(q.id) AS quality_log_rows,
    COALESCE(SUM(q.severity = 'critical'), 0) AS critical_issues,
    COALESCE(SUM(q.severity = 'warning'), 0) AS warning_issues,
    COALESCE(SUM(q.outcome = 'rejected'), 0) AS rejected_issues,
    COALESCE(SUM(q.outcome = 'failed'), 0) AS fatal_failure_issues
FROM etl_run_logs r
LEFT JOIN data_quality_logs q ON q.run_id = r.run_id
GROUP BY
    r.run_id, r.pipeline_name, r.status, r.current_stage,
    r.accepted_count, r.rejected_count, r.warning_count, r.critical_count
ORDER BY r.started_at DESC, r.run_id DESC
LIMIT 50;
