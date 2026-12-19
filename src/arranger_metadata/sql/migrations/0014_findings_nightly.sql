-- Four Findings counts, stamped once at the end of a fleet drift scan.
-- View-API is read-only, so Arranger is the only writer. Keyed by the scan's
-- correlation_id (the same run_id /stats/drift already plots).
CREATE TABLE IF NOT EXISTS arranger_metadata.findings_nightly (
    run_id TEXT PRIMARY KEY,
    findings_drift INTEGER NOT NULL,
    findings_terraform INTEGER NOT NULL,
    findings_kubernetes INTEGER NOT NULL,
    findings_tests INTEGER NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT findings_nightly_counts_nonnegative CHECK (
        findings_drift >= 0
        AND findings_terraform >= 0
        AND findings_kubernetes >= 0
        AND findings_tests >= 0
    )
);
