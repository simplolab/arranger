INSERT INTO arranger_metadata.findings_nightly (
    run_id,
    findings_drift,
    findings_terraform,
    findings_kubernetes,
    findings_tests
) VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (run_id) DO UPDATE SET
    findings_drift = GREATEST(
        arranger_metadata.findings_nightly.findings_drift,
        EXCLUDED.findings_drift
    ),
    findings_terraform = EXCLUDED.findings_terraform,
    findings_kubernetes = EXCLUDED.findings_kubernetes,
    findings_tests = EXCLUDED.findings_tests,
    recorded_at = now();
