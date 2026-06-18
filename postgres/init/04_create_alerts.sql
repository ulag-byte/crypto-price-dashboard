CREATE TABLE IF NOT EXISTS alert_log (
    id BIGSERIAL PRIMARY KEY,
    rule_name TEXT NOT NULL,
    symbol TEXT NOT NULL,
    event_time TIMESTAMPTZ NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    metric_value NUMERIC(30, 10),
    threshold_value NUMERIC(30, 10),
    source_model TEXT NOT NULL,
    sent_to_webhook BOOLEAN NOT NULL DEFAULT FALSE,
    webhook_sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT alert_log_unique_event
        UNIQUE (rule_name, symbol, event_time),

    CONSTRAINT alert_log_valid_severity
        CHECK (severity IN ('info', 'warning', 'critical'))
);

CREATE INDEX IF NOT EXISTS idx_alert_log_created_at
    ON alert_log (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_alert_log_symbol_event_time
    ON alert_log (symbol, event_time DESC);

CREATE INDEX IF NOT EXISTS idx_alert_log_rule_name
    ON alert_log (rule_name);