ALTER TABLE arranger_metadata.operation_events
DROP CONSTRAINT IF EXISTS operation_events_event_type_check;

-- statement
ALTER TABLE arranger_metadata.operation_events
ADD CONSTRAINT operation_events_event_type_check CHECK (
    event_type IN (
        'build.started',
        'build.finished',
        'deployment.started',
        'deployment.finished',
        'terraform.started',
        'terraform.finished',
        'test.started',
        'test.finished',
        'manual.started',
        'manual.finished',
        'ansible.started',
        'ansible.finished',
        'tool.started',
        'tool.finished'
    )
);
